package cn.iocoder.yudao.module.electric.service.ai;

import cn.hutool.core.collection.CollUtil;
import cn.hutool.core.util.StrUtil;
import cn.iocoder.yudao.framework.common.exception.util.ServiceExceptionUtil;
import cn.iocoder.yudao.module.electric.controller.admin.ai.vo.ElectricAiChatReqVO;
import cn.iocoder.yudao.module.electric.controller.admin.ai.vo.ElectricAiChatRespVO;
import cn.iocoder.yudao.module.electric.controller.admin.ai.vo.ElectricAiIndexSamplesReqVO;
import cn.iocoder.yudao.module.electric.controller.admin.ai.vo.ElectricAiIndexTextReqVO;
import cn.iocoder.yudao.module.electric.controller.admin.feature.vo.FeatureRespVO;
import cn.iocoder.yudao.module.electric.dal.dataobject.iqSample.IqSampleDO;
import cn.iocoder.yudao.module.electric.service.feature.FeatureService;
import cn.iocoder.yudao.module.electric.service.iqSample.IqSampleService;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import dev.langchain4j.data.embedding.Embedding;
import dev.langchain4j.mcp.McpToolProvider;
import dev.langchain4j.mcp.client.DefaultMcpClient;
import dev.langchain4j.mcp.client.McpClient;
import dev.langchain4j.mcp.client.transport.http.HttpMcpTransport;
import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.embedding.EmbeddingModel;
import dev.langchain4j.model.openai.OpenAiChatModel;
import dev.langchain4j.model.openai.OpenAiEmbeddingModel;
import dev.langchain4j.service.AiServices;
import lombok.AllArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.apache.http.HttpHost;
import org.apache.http.entity.ContentType;
import org.apache.http.entity.StringEntity;
import org.elasticsearch.client.RestClient;
import org.elasticsearch.client.Request;
import org.elasticsearch.client.Response;
import org.elasticsearch.client.ResponseException;
import org.springframework.stereotype.Service;

import jakarta.annotation.Resource;
import java.io.Closeable;
import java.io.IOException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;

@Service
@Slf4j
public class ElectricAiServiceImpl implements ElectricAiService, Closeable {

    @Resource
    private ElectricAiProperties properties;

    @Resource
    private IqSampleService iqSampleService;

    @Resource
    private FeatureService featureService;

    @Resource
    private ElectricAiDomainTools electricAiDomainTools;

    @Resource
    private ObjectMapper objectMapper;

    private volatile RuntimeBundle runtimeBundle;

    @Override
    public ElectricAiChatRespVO chat(ElectricAiChatReqVO reqVO) {
        RuntimeBundle bundle = getRuntimeBundle();
        List<ElectricAiChatRespVO.Source> sources = search(reqVO, bundle);
        String answer = bundle.assistant.chat(buildPrompt(reqVO, sources));
        return ElectricAiChatRespVO.builder()
                .answer(answer)
                .sources(sources)
                .mcpEnabled(bundle.mcpEnabled)
                .build();
    }

    @Override
    public Integer indexSamples(ElectricAiIndexSamplesReqVO reqVO) {
        RuntimeBundle bundle = getRuntimeBundle();
        List<IqSampleDO> samples = CollUtil.isEmpty(reqVO.getSampleIds())
                ? iqSampleService.getAllIqSamples()
                : iqSampleService.getIqSampleList(reqVO.getSampleIds());
        List<SegmentRecord> records = new ArrayList<>();
        boolean includeFeatures = Boolean.TRUE.equals(reqVO.getIncludeFeatures());
        for (IqSampleDO sample : samples) {
            if (sample == null) {
                continue;
            }
            records.add(buildSampleProfileRecord(sample));
            if (includeFeatures) {
                records.add(buildSampleFeatureRecord(sample));
            }
        }
        ingest(records, bundle, true);
        return records.size();
    }

    @Override
    public Integer indexText(ElectricAiIndexTextReqVO reqVO) {
        RuntimeBundle bundle = getRuntimeBundle();
        List<SegmentRecord> records = splitTextKnowledge(reqVO).stream()
                .map(segment -> new SegmentRecord(
                        "text-" + sanitize(reqVO.getTitle()) + "-" + segment.index,
                        segment.content,
                        reqVO.getTitle(),
                        "manual-text",
                        null,
                        StrUtil.blankToDefault(reqVO.getCategory(), "manual")))
                .toList();
        ingest(records, bundle, true);
        return records.size();
    }

    private List<ElectricAiChatRespVO.Source> search(ElectricAiChatReqVO reqVO, RuntimeBundle bundle) {
        int maxResults = Objects.requireNonNullElse(reqVO.getMaxResults(), properties.getElasticsearch().getMaxResults());
        double minScore = Objects.requireNonNullElse(reqVO.getMinScore(), properties.getElasticsearch().getMinScore());
        try {
            if (!indexExists(bundle.restClient)) {
                return List.of();
            }
            Embedding queryEmbedding = bundle.embeddingModel.embed(reqVO.getQuestion()).content();
            Map<String, Object> payload = Map.of(
                    "size", Math.max(maxResults * 3, maxResults),
                    "_source", List.of("text", "source", "segmentType", "sampleId", "category"),
                    "knn", Map.of(
                            "field", "embedding",
                            "query_vector", queryEmbedding.vectorAsList(),
                            "k", Math.max(maxResults * 3, maxResults),
                            "num_candidates", Math.max(maxResults * 5, 20)
                    )
            );
            Request request = new Request("POST", "/" + properties.getElasticsearch().getIndexName() + "/_search");
            request.setJsonEntity(objectMapper.writeValueAsString(payload));
            Response response = bundle.restClient.performRequest(request);
            JsonNode root = objectMapper.readTree(response.getEntity().getContent());
            List<ElectricAiChatRespVO.Source> sources = new ArrayList<>();
            for (JsonNode hit : root.path("hits").path("hits")) {
                String sampleId = hit.path("_source").path("sampleId").asText(null);
                if (!matchesSampleFilter(sampleId, reqVO.getSampleIds())) {
                    continue;
                }
                double score = hit.path("_score").asDouble(0D);
                if (score < minScore) {
                    continue;
                }
                JsonNode source = hit.path("_source");
                sources.add(ElectricAiChatRespVO.Source.builder()
                        .source(source.path("source").asText())
                        .segmentType(source.path("segmentType").asText())
                        .score(score)
                        .content(source.path("text").asText())
                        .build());
                if (sources.size() >= maxResults) {
                    break;
                }
            }
            return sources;
        } catch (Exception e) {
            log.error("[search][Elasticsearch 检索失败]", e);
            throw ServiceExceptionUtil.exception0(500, "Elasticsearch 向量检索失败: " + e.getMessage());
        }
    }

    private boolean matchesSampleFilter(String sampleId, List<Long> sampleIds) {
        if (CollUtil.isEmpty(sampleIds)) {
            return true;
        }
        return sampleId != null && sampleIds.contains(Long.valueOf(sampleId));
    }

    private String buildPrompt(ElectricAiChatReqVO reqVO, List<ElectricAiChatRespVO.Source> sources) {
        StringBuilder builder = new StringBuilder();
        builder.append("用户问题: ").append(reqVO.getQuestion()).append("\n");
        if (CollUtil.isNotEmpty(reqVO.getSampleIds())) {
            builder.append("限定样本: ").append(reqVO.getSampleIds()).append("\n");
        }
        builder.append("\n检索上下文:\n");
        if (sources.isEmpty()) {
            builder.append("未检索到直接命中的业务知识片段。\n");
        } else {
            int index = 1;
            for (ElectricAiChatRespVO.Source source : sources) {
                builder.append(index++)
                        .append(". [")
                        .append(source.getSegmentType())
                        .append("] ")
                        .append(source.getSource())
                        .append(" score=")
                        .append(source.getScore())
                        .append("\n")
                        .append(source.getContent())
                        .append("\n");
            }
        }
        builder.append("\n请结合上述上下文、可用工具和 MCP 工具回答。");
        return builder.toString();
    }

    private void ingest(List<SegmentRecord> records, RuntimeBundle bundle, boolean overwrite) {
        if (records.isEmpty()) {
            return;
        }
        try {
            List<Embedding> embeddings = bundle.embeddingModel.embedAll(records.stream().map(SegmentRecord::text).toList()).content();
            ensureIndex(bundle.restClient, embeddings.get(0).dimension());
            StringBuilder ndJson = new StringBuilder();
            for (int i = 0; i < records.size(); i++) {
                SegmentRecord record = records.get(i);
                Embedding embedding = embeddings.get(i);
                ndJson.append(objectMapper.writeValueAsString(Map.of("index", Map.of(
                        "_index", properties.getElasticsearch().getIndexName(),
                        "_id", record.id()
                )))).append('\n');
                ndJson.append(objectMapper.writeValueAsString(Map.of(
                        "text", record.text(),
                        "source", record.source(),
                        "segmentType", record.segmentType(),
                        "sampleId", record.sampleId(),
                        "category", record.category(),
                        "embedding", embedding.vectorAsList()
                ))).append('\n');
            }
            Request request = new Request("POST", "/_bulk");
            request.setEntity(new StringEntity(ndJson.toString(), ContentType.create("application/x-ndjson")));
            bundle.restClient.performRequest(request);
        } catch (Exception e) {
            log.error("[ingest][Elasticsearch 写入失败]", e);
            throw ServiceExceptionUtil.exception0(500, "Elasticsearch 向量写入失败: " + e.getMessage());
        }
    }

    private SegmentRecord buildSampleProfileRecord(IqSampleDO sample) {
        String content = """
                样本编号: %s
                文件名: %s
                介质: %s
                信号类型: %s
                特殊类型: %s
                是否注入: %s
                采样率: %s
                中心频率: %s
                带宽: %s
                参考电平: %s
                路径: %s
                """.formatted(sample.getId(), sample.getFileName(), sample.getMedium(), sample.getSignalType(),
                sample.getSignalSpecialType(), sample.getSignalInject(), sample.getSampleRate(),
                sample.getCenterFrequency(), sample.getBandwidth(), sample.getReferenceLevel(), sample.getPath());
        return new SegmentRecord("sample-profile-" + sample.getId(), content, "sample-" + sample.getId(),
                "sample-profile", String.valueOf(sample.getId()), sample.getMedium());
    }

    private SegmentRecord buildSampleFeatureRecord(IqSampleDO sample) {
        FeatureRespVO features = featureService.calculateKeyFeaturesForSample(sample.getId());
        String content = "样本 " + sample.getId() + " 的关键特征: " + (features == null ? "{}" : features.getFeatures());
        return new SegmentRecord("sample-features-" + sample.getId(), content, "sample-" + sample.getId(),
                "sample-key-features", String.valueOf(sample.getId()), sample.getMedium());
    }

    private List<TextChunk> splitTextKnowledge(ElectricAiIndexTextReqVO reqVO) {
        List<TextChunk> chunks = new ArrayList<>();
        String content = reqVO.getContent().trim();
        int maxLength = 800;
        int overlap = 120;
        int start = 0;
        int index = 0;
        while (start < content.length()) {
            int end = Math.min(content.length(), start + maxLength);
            chunks.add(new TextChunk(index++, reqVO.getTitle() + "\n" + content.substring(start, end)));
            if (end == content.length()) {
                break;
            }
            start = Math.max(end - overlap, start + 1);
        }
        return chunks;
    }

    private RuntimeBundle getRuntimeBundle() {
        if (runtimeBundle != null) {
            return runtimeBundle;
        }
        synchronized (this) {
            if (runtimeBundle == null) {
                runtimeBundle = buildRuntimeBundle();
            }
            return runtimeBundle;
        }
    }

    private RuntimeBundle buildRuntimeBundle() {
        if (!properties.isEnabled()) {
            throw ServiceExceptionUtil.exception0(400, "电磁 AI 功能未启用，请先配置 yudao.electric.ai.enabled=true");
        }
        validateProperties();
        ChatModel chatModel = OpenAiChatModel.builder()
                .apiKey(properties.getChat().getApiKey())
                .baseUrl(properties.getChat().getBaseUrl())
                .modelName(properties.getChat().getModel())
                .temperature(properties.getChat().getTemperature())
                .timeout(Duration.ofSeconds(properties.getChat().getTimeoutSeconds()))
                .build();
        EmbeddingModel embeddingModel = OpenAiEmbeddingModel.builder()
                .apiKey(properties.getEmbedding().getApiKey())
                .baseUrl(properties.getEmbedding().getBaseUrl())
                .modelName(properties.getEmbedding().getModel())
                .timeout(Duration.ofSeconds(properties.getEmbedding().getTimeoutSeconds()))
                .build();
        RestClient lowLevelClient = RestClient.builder(HttpHost.create(properties.getElasticsearch().getServerUrl())).build();

        McpClient mcpClient = null;
        McpToolProvider mcpToolProvider = null;
        boolean mcpEnabled = properties.getMcp().isEnabled() && StrUtil.isNotBlank(properties.getMcp().getSseUrl());
        if (mcpEnabled) {
            HttpMcpTransport transport = HttpMcpTransport.builder()
                    .sseUrl(properties.getMcp().getSseUrl())
                    .timeout(Duration.ofSeconds(properties.getMcp().getTimeoutSeconds()))
                    .build();
            mcpClient = DefaultMcpClient.builder()
                    .key("electric-mcp")
                    .transport(transport)
                    .build();
            mcpToolProvider = McpToolProvider.builder()
                    .mcpClients(List.of(mcpClient))
                    .build();
        }

        AiServices<ElectricAiAssistant> builder = AiServices.builder(ElectricAiAssistant.class)
                .chatModel(chatModel)
                .tools(electricAiDomainTools);
        if (mcpToolProvider != null) {
            builder.toolProvider(mcpToolProvider);
        }
        ElectricAiAssistant assistant = builder.build();
        return new RuntimeBundle(lowLevelClient, mcpClient, chatModel, embeddingModel, assistant, mcpEnabled);
    }

    private void validateProperties() {
        if (StrUtil.hasBlank(properties.getChat().getApiKey(), properties.getChat().getBaseUrl(), properties.getChat().getModel())) {
            throw ServiceExceptionUtil.exception0(400, "电磁 AI Chat 模型配置不完整");
        }
        if (StrUtil.hasBlank(properties.getEmbedding().getApiKey(), properties.getEmbedding().getBaseUrl(), properties.getEmbedding().getModel())) {
            throw ServiceExceptionUtil.exception0(400, "电磁 AI Embedding 模型配置不完整");
        }
        if (StrUtil.isBlank(properties.getElasticsearch().getServerUrl())) {
            throw ServiceExceptionUtil.exception0(400, "Elasticsearch 地址不能为空");
        }
    }

    private String sanitize(String title) {
        return title.toLowerCase().replaceAll("[^a-z0-9]+", "-");
    }

    private boolean indexExists(RestClient restClient) throws IOException {
        try {
            restClient.performRequest(new Request("HEAD", "/" + properties.getElasticsearch().getIndexName()));
            return true;
        } catch (ResponseException ex) {
            if (ex.getResponse().getStatusLine().getStatusCode() == 404) {
                return false;
            }
            throw ex;
        }
    }

    private void ensureIndex(RestClient restClient, int dimension) throws IOException {
        if (indexExists(restClient)) {
            return;
        }
        Map<String, Object> mapping = Map.of(
                "mappings", Map.of(
                        "properties", Map.of(
                                "text", Map.of("type", "text"),
                                "source", Map.of("type", "keyword"),
                                "segmentType", Map.of("type", "keyword"),
                                "sampleId", Map.of("type", "keyword"),
                                "category", Map.of("type", "keyword"),
                                "embedding", Map.of(
                                        "type", "dense_vector",
                                        "dims", dimension,
                                        "index", true,
                                        "similarity", "cosine"
                                )
                        )
                )
        );
        Request request = new Request("PUT", "/" + properties.getElasticsearch().getIndexName());
        request.setJsonEntity(objectMapper.writeValueAsString(mapping));
        restClient.performRequest(request);
    }

    @Override
    public void close() throws IOException {
        if (runtimeBundle != null) {
            runtimeBundle.close();
        }
    }

    private record SegmentRecord(String id, String text, String source, String segmentType, String sampleId, String category) {
    }

    private record TextChunk(int index, String content) {
    }

    @AllArgsConstructor
    private static class RuntimeBundle implements Closeable {
        private final RestClient restClient;
        private final McpClient mcpClient;
        private final ChatModel chatModel;
        private final EmbeddingModel embeddingModel;
        private final ElectricAiAssistant assistant;
        private final boolean mcpEnabled;

        @Override
        public void close() throws IOException {
            if (mcpClient != null) {
                mcpClient.close();
            }
            restClient.close();
        }
    }
}
