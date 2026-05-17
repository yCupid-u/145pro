package cn.iocoder.yudao.module.electric.service.ai;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

@Component
@ConfigurationProperties(prefix = "yudao.electric.ai")
@Data
public class ElectricAiProperties {

    private boolean enabled = false;

    private Chat chat = new Chat();

    private Embedding embedding = new Embedding();

    private Elasticsearch elasticsearch = new Elasticsearch();

    private Mcp mcp = new Mcp();

    @Data
    public static class Chat {
        private String apiKey;
        private String baseUrl = "http://127.0.0.1:11434/v1";
        private String model = "qwen2.5:7b-instruct";
        private Double temperature = 0.2D;
        private Integer timeoutSeconds = 60;
    }

    @Data
    public static class Embedding {
        private String apiKey;
        private String baseUrl = "http://127.0.0.1:11434/v1";
        private String model = "nomic-embed-text";
        private Integer timeoutSeconds = 60;
    }

    @Data
    public static class Elasticsearch {
        private String serverUrl = "http://127.0.0.1:9200";
        private String indexName = "electric_rag_knowledge";
        private Integer maxResults = 6;
        private Double minScore = 0.35D;
    }

    @Data
    public static class Mcp {
        private boolean enabled = false;
        private String sseUrl;
        private Integer timeoutSeconds = 30;
    }
}
