// 文件路径: src/main/java/cn/iocoder/yudao/module/denoising/controller/admin/capture/RigolCaptureController.java
package cn.iocoder.yudao.module.denoising.controller.admin.capture;

import cn.iocoder.yudao.framework.common.pojo.CommonResult;
import cn.iocoder.yudao.module.denoising.controller.admin.capture.vo.RigolCaptureReqVO;
import cn.iocoder.yudao.module.denoising.controller.admin.capture.vo.RigolConnectReqVO;
import cn.iocoder.yudao.module.denoising.service.csvrecords.CsvRecordsService;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.Data;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestTemplate;

import jakarta.annotation.Resource;
import jakarta.validation.Valid;
import java.io.IOException;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.Map;


import static cn.iocoder.yudao.framework.common.pojo.CommonResult.success;

@RestController
@RequestMapping("/denoising/rigol-capture")
@Validated
@Slf4j
public class RigolCaptureController {

    @Value("${yudao.python-service.url}")
    private String pythonServiceBaseUrl;

    @Resource
    private RestTemplate restTemplate;

    @Resource
    private CsvRecordsService csvRecordsService;

    // [新增] 用于防止重复处理已完成的任务
    private final Map<String, Boolean> processedTasks = new ConcurrentHashMap<>();

    @Resource
    private ObjectMapper objectMapper; // 注入Jackson ObjectMapper


    @PostMapping("/connect")
    public CommonResult<?> connect(@Valid @RequestBody RigolConnectReqVO reqVO) {
        String url = pythonServiceBaseUrl + "/api/rigol/connect";
        log.info("[connect][开始调用Python Rigol连接接口，请求: {}]", reqVO);
        try {
            // 直接将收到的请求体转发给Python服务
            return restTemplate.postForObject(url, reqVO, CommonResult.class);
        } catch (Exception e) {
            log.error("[connect][调用Python Rigol连接接口失败]", e);
            return CommonResult.error(500, "连接示波器失败: " + e.getMessage());
        }
    }

    /**
     * [修改] 启动一个异步采集任务
     */
    @PostMapping("/capture/start")
    public CommonResult<PythonTaskStartResponse> startCapture(@Valid @RequestBody RigolCaptureReqVO reqVO) {
        String url = pythonServiceBaseUrl + "/api/rigol/capture/start";
        log.info("[startCapture][开始调用Python Rigol异步采集启动接口，请求: {}]", reqVO);
        try {
            ResponseEntity<PythonTaskStartResponse> responseEntity = restTemplate.exchange(
                    url, HttpMethod.POST, new HttpEntity<>(reqVO), PythonTaskStartResponse.class);

            PythonTaskStartResponse response = responseEntity.getBody();
            if (response != null && "accepted".equals(response.getStatus())) {
                return CommonResult.success(response);
            } else {
                String errorMsg = response != null ? response.getMessage() : "未知错误";
                log.error("[startCapture][Python端返回启动失败: {}]", errorMsg);
                return CommonResult.error(500, "启动采集任务失败: " + errorMsg);
            }
        } catch (HttpClientErrorException e) {
            // [新增] 捕获HTTP客户端异常 (例如 4xx 错误)
            String responseBody = e.getResponseBodyAsString();
            log.error("[startCapture][调用Python服务时发生HTTP错误: {}], 响应体: {}", e.getStatusCode(), responseBody);
            try {
                // 尝试解析Python返回的错误详情
                PythonErrorResponse errorResponse = objectMapper.readValue(responseBody, PythonErrorResponse.class);
                return CommonResult.error(500, "启动采集任务失败: " + errorResponse.getDetail());
            } catch (IOException ioException) {
                // 如果解析失败，返回原始的响应体
                return CommonResult.error(500, "启动采集任务失败，无法解析错误详情: " + responseBody);
            }
        }
        catch (Exception e) {
            log.error("[startCapture][调用Python Rigol异步采集启动接口失败]", e);
            return CommonResult.error(500, "启动采集任务失败: " + e.getMessage());
        }
    }

    /**
     * [新增] 查询异步采集任务的状态
     */
    @GetMapping("/capture/status/{taskId}")
    public CommonResult<PythonCaptureStatusResponse> getCaptureStatus(@PathVariable String taskId) {
        String url = pythonServiceBaseUrl + "/api/rigol/capture/status/" + taskId;
        log.debug("[getCaptureStatus][轮询任务状态，TaskId: {}]", taskId);
        try {
            ResponseEntity<PythonCaptureStatusResponse> responseEntity = restTemplate.exchange(
                    url, HttpMethod.GET, null, PythonCaptureStatusResponse.class);

            PythonCaptureStatusResponse response = responseEntity.getBody();

            // 核心逻辑：如果任务已完成，并且是首次处理该任务，则在这里将结果写入数据库
            if (response != null && "completed".equals(response.getStatus()) && response.getResult() != null) {
                // 使用 putIfAbsent 原子操作来检查并标记任务为正在处理
                if (processedTasks.putIfAbsent(taskId, true) == null) {
                    log.info("[getCaptureStatus][任务 {} 已完成，首次处理，准备将采集记录写入数据库]", taskId);
                    try {
                        PythonCaptureStatusResponse.CaptureResult result = response.getResult();
                        RigolCaptureReqVO originalRequest = result.getOriginalRequest();
                        String filePath = result.getFilePath();

                        if (originalRequest != null && filePath != null) {
                            csvRecordsService.createCsvRecordFromRigolCapture(originalRequest, filePath);
                            log.info("[getCaptureStatus][任务 {} 的采集记录已成功写入数据库]", taskId);
                        } else {
                            log.error("[getCaptureStatus][任务 {} 已完成，但返回数据不完整，无法写入数据库]", taskId);
                        }
                    } catch (Exception e) {
                        // 即使数据库写入失败，也应将成功状态返回给前端，但需记录严重错误
                        log.error("[getCaptureStatus][任务 {} 结果写入数据库时发生严重错误]", taskId, e);
                    }
                } else {
                    log.info("[getCaptureStatus][任务 {} 已完成，但已被处理过，跳过数据库写入]", taskId);
                }
            }
            return success(response);
        } catch (Exception e) {
            log.error("[getCaptureStatus][轮询任务 {} 状态失败]", taskId, e);
            return CommonResult.error(500, "获取任务状态失败: " + e.getMessage());
        }
    }


    @PostMapping("/disconnect")
    public CommonResult<?> disconnect() {
        String url = pythonServiceBaseUrl + "/api/rigol/disconnect";
        log.info("[disconnect][开始调用Python Rigol断开连接接口]");
        try {
            return restTemplate.postForObject(url, null, CommonResult.class);
        } catch (Exception e) {
            log.error("[disconnect][调用Python Rigol断开连接接口失败]", e);
            return CommonResult.error(500, "断开连接失败: " + e.getMessage());
        }
    }

    // --- 内部 DTOs，用于解析Python服务的响应 ---
    @Data
    static class PythonTaskStartResponse {
        private String status;
        private String message;
        @JsonProperty("task_id")
        private String taskId;
    }

    @Data
    static class PythonCaptureStatusResponse {
        private String status;
        private String message;
        private CaptureResult result;

        @Data
        static class CaptureResult {
            @JsonProperty("file_path")
            private String filePath;

            @JsonProperty("channels_captured")
            private List<String> channelsCaptured;

            @JsonProperty("original_request")
            private RigolCaptureReqVO originalRequest;
        }
    }

    // [新增] 用于解析Python FastAPI错误响应的DTO
    @Data
    static class PythonErrorResponse {
        private String detail;
    }
}

