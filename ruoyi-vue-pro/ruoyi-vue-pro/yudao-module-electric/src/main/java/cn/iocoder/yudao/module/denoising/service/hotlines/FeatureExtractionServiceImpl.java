 // 文件 4: service/hotlines/FeatureExtractionServiceImpl.java
// 说明: 服务接口的实现。注意 @Value 中的属性名，需要在 application.yml 中配置。
package cn.iocoder.yudao.module.denoising.service.hotlines;

import cn.iocoder.yudao.framework.common.exception.util.ServiceExceptionUtil;
import cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo.FeatureExtractionReqVO;
import cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo.FeatureExtractionRespVO;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.annotation.Resource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.client.RestTemplate;

import static cn.iocoder.yudao.module.denoising.enums.ErrorCodeConstants.FEATURE_EXTRACTION_ANALYZE_FAILED;

@Service
@Validated
public class FeatureExtractionServiceImpl implements FeatureExtractionService {

    @Value("${model-server.python-api.feature-extraction-url}") // 注意：请在配置文件中添加此项
    private String featureExtractionUrl;

    @Resource
    private RestTemplate restTemplate;

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Override
    public FeatureExtractionRespVO analyzeFeatureExtraction(FeatureExtractionReqVO reqVO) {
        try {
            String jsonPayload = objectMapper.writeValueAsString(reqVO);
            System.out.println("[DEBUG] Sending request to Python service: " + featureExtractionUrl);
            System.out.println("[DEBUG] Request JSON payload: " + jsonPayload);

            return restTemplate.postForObject(featureExtractionUrl, reqVO, FeatureExtractionRespVO.class);
        } catch (Exception e) {
            System.err.println("[ERROR] Error calling Python feature extraction service: " + featureExtractionUrl);
            e.printStackTrace();

            if (e instanceof org.springframework.web.client.HttpClientErrorException.UnprocessableEntity httpError) {
                String responseBody = httpError.getResponseBodyAsString();
                System.err.println("[ERROR] Python service 422 Error Response Body: " + responseBody);
                throw ServiceExceptionUtil.exception(FEATURE_EXTRACTION_ANALYZE_FAILED, "Python 服务返回错误: " + responseBody);
            } else {
                throw ServiceExceptionUtil.exception(FEATURE_EXTRACTION_ANALYZE_FAILED, "调用 Python 服务失败: " + e.getMessage());
            }
        }
    }
}