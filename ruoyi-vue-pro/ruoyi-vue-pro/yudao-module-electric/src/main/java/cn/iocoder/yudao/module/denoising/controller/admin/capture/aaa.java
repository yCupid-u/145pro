////// 文件路径: src/main/java/cn/iocoder/yudao/module/denoising/controller/admin/capture/RigolCaptureController.java
////package cn.iocoder.yudao.module.denoising.controller.admin.capture;
////
////import cn.iocoder.yudao.framework.common.pojo.CommonResult;
////import cn.iocoder.yudao.module.denoising.controller.admin.capture.vo.RigolCaptureReqVO;
////import cn.iocoder.yudao.module.denoising.controller.admin.capture.vo.RigolConnectReqVO;
////import cn.iocoder.yudao.module.denoising.service.csvrecords.CsvRecordsService;
////import com.fasterxml.jackson.annotation.JsonProperty;
////import lombok.Data;
////import lombok.extern.slf4j.Slf4j;
////import org.springframework.beans.factory.annotation.Value;
////import org.springframework.http.HttpEntity;
////import org.springframework.http.HttpHeaders;
////import org.springframework.http.HttpMethod;
////import org.springframework.http.MediaType;
////import org.springframework.http.ResponseEntity;
////import org.springframework.validation.annotation.Validated;
////import org.springframework.web.bind.annotation.*;
////import org.springframework.web.client.RestTemplate;
////
////import jakarta.annotation.Resource;
////import jakarta.validation.Valid;
////import java.util.List;
////
////import static cn.iocoder.yudao.framework.common.pojo.CommonResult.success;
////
////@RestController
////@RequestMapping("/denoising/rigol-capture")
////@Validated
////@Slf4j
////public class RigolCaptureController {
////
////    @Value("${yudao.python-service.url}")
////    private String pythonServiceBaseUrl;
////
////    @Resource
////    private RestTemplate restTemplate;
////
////    @Resource
////    private CsvRecordsService csvRecordsService;
////
////    @PostMapping("/connect")
////    public CommonResult<String> connect(@Valid @RequestBody RigolConnectReqVO reqVO) {
////        String url = pythonServiceBaseUrl + "/api/rigol/connect";
////        log.info("[connect][开始调用Python Rigol连接接口，请求: {}]", reqVO);
////        try {
////            // 直接将收到的请求体转发给Python服务
////            return restTemplate.postForObject(url, reqVO, CommonResult.class);
////        } catch (Exception e) {
////            log.error("[connect][调用Python Rigol连接接口失败]", e);
////            return CommonResult.error(500, "连接示波器失败: " + e.getMessage());
////        }
////    }
////
////    @PostMapping("/capture")
////    public CommonResult<PythonCaptureResponse> capture(@Valid @RequestBody RigolCaptureReqVO reqVO) {
////        String url = pythonServiceBaseUrl + "/api/rigol/capture";
////        log.info("[capture][开始调用Python Rigol采集接口，请求: {}]", reqVO);
////        try {
////            HttpHeaders headers = new HttpHeaders();
////            headers.setContentType(MediaType.APPLICATION_JSON);
////            HttpEntity<RigolCaptureReqVO> requestEntity = new HttpEntity<>(reqVO, headers);
////
////            // 调用Python服务
////            ResponseEntity<PythonCaptureResponse> responseEntity = restTemplate.exchange(
////                    url, HttpMethod.POST, requestEntity, PythonCaptureResponse.class);
////
////            PythonCaptureResponse response = responseEntity.getBody();
////
////            // 如果采集成功并且返回了文件路径，则将记录保存到数据库
////            if (response != null && "success".equals(response.getStatus()) && response.getFilePath() != null) {
////                log.info("[capture][Python端采集成功，文件路径: {}，准备写入数据库...]", response.getFilePath());
////                csvRecordsService.createCsvRecordFromRigolCapture(reqVO, response.getFilePath());
////                log.info("[capture][Rigol采集记录已成功写入数据库]");
////            }
////
////            return success(response);
////        } catch (Exception e) {
////            log.error("[capture][调用Python Rigol采集接口失败]", e);
////            return CommonResult.error(500, "采集失败: " + e.getMessage());
////        }
////    }
////
////    @PostMapping("/disconnect")
////    public CommonResult<String> disconnect() {
////        String url = pythonServiceBaseUrl + "/api/rigol/disconnect";
////        log.info("[disconnect][开始调用Python Rigol断开连接接口]");
////        try {
////            return restTemplate.postForObject(url, null, CommonResult.class);
////        } catch (Exception e) {
////            log.error("[disconnect][调用Python Rigol断开连接接口失败]", e);
////            return CommonResult.error(500, "断开连接失败: " + e.getMessage());
////        }
////    }
////
////    // --- 内部 DTOs，用于解析Python服务的响应 ---
////    @Data
////    static class PythonCaptureResponse {
////        private String status;
////        private String message;
////        @JsonProperty("file_path")
////        private String filePath;
////        @JsonProperty("channels_captured")
////        private List<String> channelsCaptured;
////    }
////}
//
//
//// 文件路径: src/main/java/cn/iocoder/yudao/module/denoising/controller/admin/capture/RigolCaptureController.java
//package cn.iocoder.yudao.module.denoising.controller.admin.capture;
//
//import cn.iocoder.yudao.framework.common.pojo.CommonResult;
//import cn.iocoder.yudao.module.denoising.controller.admin.capture.vo.RigolCaptureReqVO;
//import cn.iocoder.yudao.module.denoising.controller.admin.capture.vo.RigolConnectReqVO;
//import cn.iocoder.yudao.module.denoising.service.csvrecords.CsvRecordsService;
//import com.fasterxml.jackson.annotation.JsonProperty;
//import lombok.Data;
//import lombok.extern.slf4j.Slf4j;
//import org.springframework.beans.factory.annotation.Value;
//import org.springframework.core.ParameterizedTypeReference;
//import org.springframework.http.HttpEntity;
//import org.springframework.http.HttpHeaders;
//import org.springframework.http.HttpMethod;
//import org.springframework.http.MediaType;
//import org.springframework.http.ResponseEntity;
//import org.springframework.validation.annotation.Validated;
//import org.springframework.web.bind.annotation.*;
//import org.springframework.web.client.RestTemplate;
//
//import jakarta.annotation.Resource;
//import jakarta.validation.Valid;
//import java.util.List;
//import java.util.Objects;
//
//import static cn.iocoder.yudao.framework.common.pojo.CommonResult.success;
//
//@RestController
//@RequestMapping("/denoising/rigol-capture")
//@Validated
//@Slf4j
//public class RigolCaptureController {
//
//    @Value("${yudao.python-service.url}")
//    private String pythonServiceBaseUrl;
//
//    @Resource
//    private RestTemplate restTemplate;
//
//    @Resource
//    private CsvRecordsService csvRecordsService;
//
//    @PostMapping("/connect")
//    public CommonResult<?> connect(@Valid @RequestBody RigolConnectReqVO reqVO) {
//        String url = pythonServiceBaseUrl + "/api/rigol/connect";
//        log.info("[connect][开始调用Python Rigol连接接口，请求: {}]", reqVO);
//        try {
//            return restTemplate.postForObject(url, reqVO, CommonResult.class);
//        } catch (Exception e) {
//            log.error("[connect][调用Python Rigol连接接口失败]", e);
//            return CommonResult.error(500, "连接示波器失败: " + e.getMessage());
//        }
//    }
//
//    /**
//     * [修改] 启动一个异步采集任务
//     */
//    @PostMapping("/capture/start")
//    public CommonResult<PythonTaskStartResponse> startCapture(@Valid @RequestBody RigolCaptureReqVO reqVO) {
//        String url = pythonServiceBaseUrl + "/api/rigol/capture/start";
//        log.info("[startCapture][开始调用Python Rigol异步采集启动接口，请求: {}]", reqVO);
//        try {
//            ResponseEntity<PythonTaskStartResponse> responseEntity = restTemplate.exchange(
//                    url, HttpMethod.POST, new HttpEntity<>(reqVO), PythonTaskStartResponse.class);
//            return success(responseEntity.getBody());
//        } catch (Exception e) {
//            log.error("[startCapture][调用Python Rigol异步采集启动接口失败]", e);
//            return CommonResult.error(500, "启动采集任务失败: " + e.getMessage());
//        }
//    }
//
//    /**
//     * [新增] 查询异步采集任务的状态
//     */
//    @GetMapping("/capture/status/{taskId}")
//    public CommonResult<PythonCaptureStatusResponse> getCaptureStatus(@PathVariable String taskId) {
//        String url = pythonServiceBaseUrl + "/api/rigol/capture/status/" + taskId;
//        log.debug("[getCaptureStatus][轮询任务状态，TaskId: {}]", taskId);
//        try {
//            ResponseEntity<PythonCaptureStatusResponse> responseEntity = restTemplate.exchange(
//                    url, HttpMethod.GET, null, new ParameterizedTypeReference<PythonCaptureStatusResponse>() {});
//
//            PythonCaptureStatusResponse response = responseEntity.getBody();
//
//            // 核心逻辑：如果任务已完成，则在这里将结果写入数据库
//            if (response != null && "completed".equals(response.getStatus()) && response.getResult() != null) {
//                log.info("[getCaptureStatus][任务 {} 已完成，准备将采集记录写入数据库]", taskId);
//                try {
//                    // 从返回结果中提取原始请求参数和文件路径
//                    PythonCaptureStatusResponse.CaptureResult result = response.getResult();
//                    RigolCaptureReqVO originalRequest = result.getOriginalRequest();
//                    String filePath = result.getFilePath();
//
//                    if (originalRequest != null && filePath != null) {
//                        csvRecordsService.createCsvRecordFromRigolCapture(originalRequest, filePath);
//                        log.info("[getCaptureStatus][任务 {} 的采集记录已成功写入数据库]", taskId);
//                    } else {
//                        log.error("[getCaptureStatus][任务 {} 已完成，但返回数据不完整，无法写入数据库]", taskId);
//                    }
//                } catch (Exception e) {
//                    // 即使数据库写入失败，也应将成功状态返回给前端，但需记录严重错误
//                    log.error("[getCaptureStatus][任务 {} 结果写入数据库时发生严重错误]", taskId, e);
//                }
//            }
//            return success(response);
//        } catch (Exception e) {
//            log.error("[getCaptureStatus][轮询任务 {} 状态失败]", taskId, e);
//            return CommonResult.error(500, "获取任务状态失败: " + e.getMessage());
//        }
//    }
//
//
//    @PostMapping("/disconnect")
//    public CommonResult<?> disconnect() {
//        String url = pythonServiceBaseUrl + "/api/rigol/disconnect";
//        log.info("[disconnect][开始调用Python Rigol断开连接接口]");
//        try {
//            return restTemplate.postForObject(url, null, CommonResult.class);
//        } catch (Exception e) {
//            log.error("[disconnect][调用Python Rigol断开连接接口失败]", e);
//            return CommonResult.error(500, "断开连接失败: " + e.getMessage());
//        }
//    }
//
//    // --- 内部 DTOs，用于解析Python服务的响应 ---
//    @Data
//    static class PythonTaskStartResponse {
//        private String status;
//        private String message;
//        @JsonProperty("task_id")
//        private String taskId;
//    }
//
//    @Data
//    static class PythonCaptureStatusResponse {
//        private String status;
//        private String message;
//        private CaptureResult result;
//
//        @Data
//        static class CaptureResult {
//            @JsonProperty("file_path")
//            private String filePath;
//
//            @JsonProperty("channels_captured")
//            private List<String> channelsCaptured;
//
//            @JsonProperty("original_request")
//            private RigolCaptureReqVO originalRequest;
//        }
//    }
//}
//
//
