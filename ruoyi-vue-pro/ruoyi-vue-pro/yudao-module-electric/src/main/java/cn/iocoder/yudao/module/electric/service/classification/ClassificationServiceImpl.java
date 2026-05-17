package cn.iocoder.yudao.module.electric.service.classification;

import cn.iocoder.yudao.framework.common.exception.ServiceException;
import cn.iocoder.yudao.module.electric.controller.admin.classification.vo.Layer2ResultVO;
import cn.iocoder.yudao.module.electric.controller.admin.classification.vo.TwoLayerClassificationResultVO;
import cn.iocoder.yudao.module.electric.dal.dataobject.iqSample.IqSampleDO;
import cn.iocoder.yudao.module.electric.service.iqSample.IqSampleService;
import cn.iocoder.yudao.module.electric.service.python.PythonServiceClient;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.util.CollectionUtils;

import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

@Slf4j
@Service
public class ClassificationServiceImpl implements ClassificationService {

    @Resource
    private IqSampleService iqSampleService;

    @Resource
    private PythonServiceClient pythonServiceClient;

    @Resource
    private ObjectMapper objectMapper;

    @Value("${model-server.python-api.layer1-url}")
    private String layer1ApiUrl;
    @Value("${model-server.python-api.layer2-serial-url}")
    private String layer2SerialApiUrl;
    @Value("${model-server.python-api.layer2-network-url}")
    private String layer2NetworkApiUrl;
    @Value("${model-server.python-api.layer2-vga-url}")
    private String layer2VgaApiUrl;
    @Value("${model-server.python-api.layer2-twisted-pair-url}")
    private String layer2TwistedPairApiUrl;

    @Override
    public TwoLayerClassificationResultVO performLayer1Classification(List<Long> ids) {
        log.info("[classification.layer1] start, ids={}", ids);

        List<IqSampleDO> samples = iqSampleService.getIqSampleList(ids);
        if (CollectionUtils.isEmpty(samples)) {
            return new TwoLayerClassificationResultVO();
        }

        List<String> allFilePaths = samples.stream().map(IqSampleDO::getPath).collect(Collectors.toList());
        Map<String, IqSampleDO> pathToSampleMap = samples.stream()
                .collect(Collectors.toMap(IqSampleDO::getPath, Function.identity(), (v1, v2) -> v1));

        PythonLayer1Request layer1Request = new PythonLayer1Request(allFilePaths);
        String responseBody;
        try {
            responseBody = pythonServiceClient.post("classification.layer1", layer1ApiUrl, layer1Request, String.class);
        } catch (Exception e) {
            log.error("[classification.layer1] Python call failed, url={}", layer1ApiUrl, e);
            throw new ServiceException(500, "调用 Python 第一层分类服务失败: " + e.getMessage());
        }

        if (responseBody == null) {
            throw new ServiceException(500, "Python 第一层分类服务返回为空");
        }

        PythonLayer1Response[] layer1Responses;
        try {
            layer1Responses = objectMapper.readValue(responseBody, PythonLayer1Response[].class);
        } catch (Exception e) {
            log.error("[classification.layer1] failed to parse Python response, body={}", responseBody, e);
            throw new ServiceException(500, "解析 Python 第一层分类响应失败");
        }

        if (layer1Responses == null) {
            throw new ServiceException(500, "Python 第一层分类服务返回为空");
        }

        TwoLayerClassificationResultVO finalResult = new TwoLayerClassificationResultVO();
        for (PythonLayer1Response resp : layer1Responses) {
            IqSampleDO sample = pathToSampleMap.get(resp.getFilePath());
            if (sample == null) {
                continue;
            }
            if (resp.getError() != null && !resp.getError().isEmpty()) {
                log.error("[classification.layer1] Python failed to analyze file={}, error={}",
                        resp.getFilePath(), resp.getError());
                continue;
            }
            String cableType = resp.getFinalPrediction();
            float confidence = calculateConfidence(cableType, resp.getTotalSlices(), resp.getTypeCounts());
            finalResult.addLayer1Result(sample.getId(), sample.getFileName(), cableType, confidence);
        }
        return finalResult;
    }

    @Override
    public Layer2ResultVO performBaudRateClassification(List<Long> ids, List<String> signalSpecialTypes) {
        return callLayer2PythonService(ids, layer2SerialApiUrl, signalSpecialTypes, "classification.layer2.serial");
    }

    @Override
    public Layer2ResultVO performNetworkProtocolClassification(List<Long> ids, List<String> signalSpecialTypes) {
        return callLayer2PythonService(ids, layer2NetworkApiUrl, signalSpecialTypes, "classification.layer2.network");
    }

    @Override
    public Layer2ResultVO performVgaClassification(List<Long> ids, List<String> signalSpecialTypes) {
        return callLayer2PythonService(ids, layer2VgaApiUrl, signalSpecialTypes, "classification.layer2.vga");
    }

    @Override
    public Layer2ResultVO performTwistedPairClassification(List<Long> ids, List<String> signalSpecialTypes) {
        return callLayer2PythonService(ids, layer2TwistedPairApiUrl, signalSpecialTypes, "classification.layer2.twistedPair");
    }

    private Layer2ResultVO callLayer2PythonService(List<Long> ids, String apiUrl,
                                                   List<String> signalSpecialTypes, String operation) {
        List<IqSampleDO> samples = iqSampleService.getIqSampleList(ids);
        if (CollectionUtils.isEmpty(samples)) {
            throw new ServiceException(400, "没有有效的样本可供分析");
        }
        List<String> filePaths = samples.stream().map(IqSampleDO::getPath).collect(Collectors.toList());
        if (filePaths.size() != signalSpecialTypes.size()) {
            log.error("[{}] file/type size mismatch, files={}, types={}", operation, filePaths.size(), signalSpecialTypes.size());
            throw new ServiceException(400, "样本数量与特殊类型数量不匹配");
        }

        PythonLayer2Request request = new PythonLayer2Request(filePaths, signalSpecialTypes);
        Layer2ResultVO result = pythonServiceClient.post(operation, apiUrl, request, Layer2ResultVO.class);
        if (result == null) {
            log.warn("[{}] Python service returned null", operation);
        }
        return result;
    }

    private float calculateConfidence(String cableType, Integer totalSlices, Map<String, Integer> typeCounts) {
        if (cableType == null || totalSlices == null || totalSlices <= 0 || typeCounts == null) {
            return 0.0f;
        }
        Integer countForPrediction = typeCounts.get(cableType);
        return countForPrediction == null ? 0.0f : (float) countForPrediction / totalSlices;
    }

    private static class PythonLayer1Request {
        @JsonProperty("iq_file_paths")
        private final List<String> iqFilePaths;

        public PythonLayer1Request(List<String> iqFilePaths) {
            this.iqFilePaths = iqFilePaths;
        }

        public List<String> getIqFilePaths() {
            return iqFilePaths;
        }
    }

    private static class PythonLayer1Response {
        @JsonProperty("file_path")
        private String filePath;
        @JsonProperty("final_prediction")
        private String finalPrediction;
        @JsonProperty("total_slices")
        private Integer totalSlices;
        @JsonProperty("type_counts")
        private Map<String, Integer> typeCounts;
        @JsonProperty("error")
        private String error;

        public String getFilePath() {
            return filePath;
        }

        public String getFinalPrediction() {
            return finalPrediction;
        }

        public Integer getTotalSlices() {
            return totalSlices;
        }

        public Map<String, Integer> getTypeCounts() {
            return typeCounts;
        }

        public String getError() {
            return error;
        }
    }

    private static class PythonLayer2Request {
        @JsonProperty("iq_file_paths")
        private final List<String> iqFilePaths;
        @JsonProperty("signal_special_types")
        private final List<String> signalSpecialTypes;

        public PythonLayer2Request(List<String> iqFilePaths, List<String> signalSpecialTypes) {
            this.iqFilePaths = iqFilePaths;
            this.signalSpecialTypes = signalSpecialTypes;
        }

        public List<String> getIqFilePaths() {
            return iqFilePaths;
        }

        public List<String> getSignalSpecialTypes() {
            return signalSpecialTypes;
        }
    }
}
