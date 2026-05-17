package cn.iocoder.yudao.module.denoising.service.hotlines;

import cn.iocoder.yudao.framework.common.exception.util.ServiceExceptionUtil;
import cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo.GradCAMAnalyzeReqVO;
import cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo.GradCAMAnalyzeRespVO;
// 移除 org.slf4j.Logger 和 org.slf4j.LoggerFactory 导入

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.client.RestTemplate;
import jakarta.annotation.Resource;
import com.fasterxml.jackson.databind.ObjectMapper; // 仍然需要 Jackson 的 ObjectMapper 来手动序列化，方便打印 JSON

import static cn.iocoder.yudao.module.denoising.enums.ErrorCodeConstants.GRAD_CAM_ANALYZE_FAILED;

@Service
@Validated
public class GradCAMServiceImpl implements GradCAMService {

    // 不需要初始化 Logger
    // private static final Logger logger = LoggerFactory.getLogger(GradCAMServiceImpl.class);

    @Value("${model-server.python-api.grad-cam-analyze-url}")
    private String gradCamAnalyzeUrl;

    @Resource
    private RestTemplate restTemplate;

    // 添加一个 ObjectMapper 用于手动序列化，方便调试
    private final ObjectMapper objectMapper = new ObjectMapper();

    @Override
    public GradCAMAnalyzeRespVO analyzeGradCAM(GradCAMAnalyzeReqVO reqVO) {
        try {
            // 【核心调试点】打印即将发送的请求体内容
            System.out.println("[DEBUG] Sending request to Python service: " + gradCamAnalyzeUrl);
            System.out.println("[DEBUG] Request VO (Java object): " + reqVO.toString()); // 使用 toString() 方法

            // 尝试手动将 reqVO 序列化为 JSON 字符串，并打印出来，看是否符合预期
            String jsonPayload = objectMapper.writeValueAsString(reqVO);
            System.out.println("[DEBUG] Request JSON payload (before sending): " + jsonPayload);

            // 发送请求
            return restTemplate.postForObject(gradCamAnalyzeUrl, reqVO, GradCAMAnalyzeRespVO.class);
        } catch (Exception e) {
            System.err.println("[ERROR] Error calling Python service: " + gradCamAnalyzeUrl);
            e.printStackTrace(); // 打印完整堆栈跟踪

            // Python 返回 422 错误时，e 是 HttpClientErrorException$UnprocessableEntity
            if (e instanceof org.springframework.web.client.HttpClientErrorException.UnprocessableEntity) {
                org.springframework.web.client.HttpClientErrorException.UnprocessableEntity httpError =
                        (org.springframework.web.client.HttpClientErrorException.UnprocessableEntity) e;
                String responseBody = httpError.getResponseBodyAsString();
                System.err.println("[ERROR] Python service 422 Error Response Body: " + responseBody);
                throw ServiceExceptionUtil.exception(GRAD_CAM_ANALYZE_FAILED, "Python 服务返回错误: " + responseBody);
            } else {
                throw ServiceExceptionUtil.exception(GRAD_CAM_ANALYZE_FAILED, "调用 Python 服务失败: " + e.getMessage());
            }
        }
    }
}