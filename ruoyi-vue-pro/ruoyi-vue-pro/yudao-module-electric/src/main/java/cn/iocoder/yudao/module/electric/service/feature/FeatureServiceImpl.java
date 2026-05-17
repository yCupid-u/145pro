package cn.iocoder.yudao.module.electric.service.feature;

import cn.iocoder.yudao.framework.common.exception.util.ServiceExceptionUtil;
import cn.iocoder.yudao.module.electric.controller.admin.feature.vo.FeatureRespVO;
import cn.iocoder.yudao.module.electric.dal.dataobject.iqSample.IqSampleDO;
import cn.iocoder.yudao.module.electric.service.iqSample.IqSampleService;
import cn.iocoder.yudao.module.electric.service.python.PythonServiceClient;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.annotation.Resource;
import lombok.Data;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

import static cn.iocoder.yudao.module.electric.enums.FeatureErrorCodeConstants.PYTHON_SERVICE_INVOKE_FAILED;
import static cn.iocoder.yudao.module.electric.enums.FeatureErrorCodeConstants.SAMPLE_NOT_EXISTS;

@Service
@Slf4j
public class FeatureServiceImpl implements FeatureService {

    @Resource
    private IqSampleService iqSampleService;

    @Resource
    private PythonServiceClient pythonServiceClient;

    @Data
    private static class AllFeaturesResponseDTO {
        private String message;
        private List<List<Double>> features;
    }

    @Data
    private static class KeyFeaturesResponseDTO {
        private String message;
        @JsonProperty("selected_features")
        private List<String> selectedFeatures;
        @JsonProperty("feature_values")
        private List<List<Double>> featureValues;
    }

    @Override
    public FeatureRespVO calculateAllFeaturesForSample(Long sampleId) {
        IqSampleDO sample = getSampleOrThrow(sampleId);
        Map<String, Object> requestBody = createRequestBody(sample);

        try {
            log.info("[calculateAllFeatures] calling Python service, requestBody={}", requestBody);
            AllFeaturesResponseDTO responseBody = Optional.ofNullable(pythonServiceClient.post(
                            "feature.extract", "/api/feature/extract", requestBody, AllFeaturesResponseDTO.class))
                    .orElseThrow(() -> new IllegalStateException("Python service for all features returned empty body"));

            Map<String, List<Double>> featuresMap = transformAllFeatures(responseBody.getFeatures());
            return FeatureRespVO.builder().message(responseBody.getMessage()).features(featuresMap).build();
        } catch (Exception e) {
            log.error("[calculateAllFeatures] Python service call failed", e);
            throw ServiceExceptionUtil.exception(PYTHON_SERVICE_INVOKE_FAILED);
        }
    }

    @Override
    public FeatureRespVO calculateKeyFeaturesForSample(Long sampleId) {
        IqSampleDO sample = getSampleOrThrow(sampleId);
        Map<String, Object> requestBody = createRequestBody(sample);

        try {
            log.info("[calculateKeyFeatures] calling Python service, requestBody={}", requestBody);
            KeyFeaturesResponseDTO responseBody = Optional.ofNullable(pythonServiceClient.post(
                            "feature.medium", "/api/feature/medium", requestBody, KeyFeaturesResponseDTO.class))
                    .orElseThrow(() -> new IllegalStateException("Python service for key features returned empty body"));

            Map<String, List<Double>> featuresMap = transformKeyFeatures(responseBody.getSelectedFeatures(), responseBody.getFeatureValues());
            return FeatureRespVO.builder().message(responseBody.getMessage()).features(featuresMap).build();
        } catch (Exception e) {
            log.error("[calculateKeyFeatures] Python service call failed", e);
            throw ServiceExceptionUtil.exception(PYTHON_SERVICE_INVOKE_FAILED);
        }
    }

    private IqSampleDO getSampleOrThrow(Long sampleId) {
        return Optional.ofNullable(iqSampleService.getIqSample(sampleId))
                .orElseThrow(() -> ServiceExceptionUtil.exception(SAMPLE_NOT_EXISTS));
    }

    private Map<String, Object> createRequestBody(IqSampleDO sample) {
        Map<String, Object> requestBody = new HashMap<>();
        requestBody.put("file_path", sample.getPath().replace("\\", "/"));
        requestBody.put("medium", sample.getMedium());
        requestBody.put("scale_factor", sample.getScaleFactor());
        return requestBody;
    }

    private List<String> getAllFeatureNames() {
        return Arrays.asList("均值", "方差", "偏度", "峭度", "标准差", "均方根", "方根幅值",
                "整流平均值", "峰峰值", "波形因子", "峰值因子", "裕度因子", "脉冲因子");
    }

    private Map<String, List<Double>> transformAllFeatures(List<List<Double>> rowBasedFeatures) {
        if (rowBasedFeatures == null || rowBasedFeatures.isEmpty()) {
            return Collections.emptyMap();
        }
        return transformToColumnar(getAllFeatureNames(), rowBasedFeatures);
    }

    private Map<String, List<Double>> transformKeyFeatures(List<String> names, List<List<Double>> values) {
        if (names == null || values == null || names.isEmpty() || values.isEmpty()) {
            return Collections.emptyMap();
        }
        return transformToColumnar(names, values);
    }

    private Map<String, List<Double>> transformToColumnar(List<String> names, List<List<Double>> values) {
        return IntStream.range(0, names.size())
                .boxed()
                .collect(Collectors.toMap(
                        names::get,
                        i -> values.stream().map(row -> row.get(i)).collect(Collectors.toList()),
                        (v1, v2) -> v1,
                        LinkedHashMap::new
                ));
    }
}
