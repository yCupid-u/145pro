package cn.iocoder.yudao.module.electric.controller.admin.capture;

import cn.iocoder.yudao.framework.common.pojo.CommonResult;
import cn.iocoder.yudao.module.electric.controller.admin.capture.vo.CaptureTaskCreateReqVO;
import cn.iocoder.yudao.module.electric.dal.dataobject.capture.CaptureTaskDO;
import cn.iocoder.yudao.module.electric.service.capture.CaptureTaskService;
import cn.iocoder.yudao.module.electric.service.iqSample.IqSampleService;
import cn.iocoder.yudao.module.electric.service.python.PythonServiceClient;
import cn.iocoder.yudao.module.electric.service.python.dto.PythonCaptureStatusRespDTO;
import cn.iocoder.yudao.module.electric.service.python.dto.PythonCaptureTaskRespDTO;
import jakarta.annotation.Resource;
import jakarta.validation.Valid;
import lombok.extern.slf4j.Slf4j;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static cn.iocoder.yudao.framework.common.pojo.CommonResult.success;

@RestController
@RequestMapping("/electric/capture")
@Validated
@Slf4j
public class CaptureController {

    @Resource
    private PythonServiceClient pythonServiceClient;

    @Resource
    private IqSampleService iqSampleService;

    @Resource
    private CaptureTaskService captureTaskService;

    @PostMapping("/device/connect")
    public CommonResult<?> connectDevice() {
        try {
            String response = pythonServiceClient.post("capture.device.connect", "/api/device/connect", null, String.class);
            return success(response);
        } catch (Exception e) {
            log.error("[connectDevice][python call failed]", e);
            return CommonResult.error(500, "调用设备连接接口失败: " + e.getMessage());
        }
    }

    @PostMapping("/device/disconnect")
    public CommonResult<?> disconnectDevice() {
        try {
            String response = pythonServiceClient.post("capture.device.disconnect", "/api/device/disconnect", null, String.class);
            return success(response);
        } catch (Exception e) {
            log.error("[disconnectDevice][python call failed]", e);
            return CommonResult.error(500, "调用设备断开接口失败: " + e.getMessage());
        }
    }

    @PostMapping("/start")
    public CommonResult<PythonCaptureTaskRespDTO> startCapture(@Valid @RequestBody CaptureTaskCreateReqVO reqDTO) {
        log.info("[startCapture][request: {}]", reqDTO);
        try {
            PythonCaptureTaskRespDTO response = pythonServiceClient.post(
                    "capture.start", "/api/capture/start", reqDTO, PythonCaptureTaskRespDTO.class);

            if (response != null && "accepted".equals(response.getStatus()) && response.getTaskId() != null) {
                captureTaskService.createAcceptedTask(response.getTaskId(), reqDTO, response.getMessage());
                log.info("[startCapture][task {} persisted]", response.getTaskId());
            }
            return success(response);
        } catch (Exception e) {
            log.error("[startCapture][python call failed]", e);
            return CommonResult.error(500, "调用采集启动接口失败: " + e.getMessage());
        }
    }

    @GetMapping("/status/{taskId}")
    public CommonResult<PythonCaptureStatusRespDTO> getCaptureStatus(@PathVariable String taskId) {
        try {
            PythonCaptureStatusRespDTO response = pythonServiceClient.get(
                    "capture.status", "/api/capture/status/" + taskId, PythonCaptureStatusRespDTO.class);
            if (response == null) {
                return success(null);
            }

            CaptureTaskDO storedTask = captureTaskService.getTask(taskId);
            boolean alreadyCompleted = storedTask != null && "completed".equals(storedTask.getStatus());
            if ("completed".equals(response.getStatus())) {
                handleCompletedTask(taskId, response, alreadyCompleted);
            } else {
                captureTaskService.markRunning(taskId, response);
            }
            return success(response);
        } catch (Exception e) {
            log.error("[getCaptureStatus][python call failed, taskId={}]", taskId, e);
            captureTaskService.markFailed(taskId, e.getMessage());
            return CommonResult.error(500, "调用状态查询接口失败: " + e.getMessage());
        }
    }

    @PostMapping("/stop/{taskId}")
    public CommonResult<?> stopCapture(@PathVariable String taskId) {
        try {
            String response = pythonServiceClient.post("capture.stop", "/api/capture/stop/" + taskId, null, String.class);
            captureTaskService.markStopped(taskId, response);
            return success(response);
        } catch (Exception e) {
            log.error("[stopCapture][python call failed, taskId={}]", taskId, e);
            captureTaskService.markFailed(taskId, e.getMessage());
            return CommonResult.error(500, "调用停止采集接口失败: " + e.getMessage());
        }
    }

    private void handleCompletedTask(String taskId, PythonCaptureStatusRespDTO response, boolean alreadyCompleted) {
        if (alreadyCompleted) {
            return;
        }
        CaptureTaskCreateReqVO params = captureTaskService.getRequestPayload(taskId);
        if (params == null) {
            log.warn("[getCaptureStatus][task {} completed but request payload is missing]", taskId);
            captureTaskService.markCompleted(taskId, response);
            return;
        }
        if (response.getFiles() == null || response.getFiles().isEmpty()) {
            captureTaskService.markCompleted(taskId, response);
            return;
        }
        try {
            iqSampleService.createIqSamplesFromSlices(
                    params,
                    response.getFiles(),
                    response.getSampleRate(),
                    response.getScaleFactor()
            );
            captureTaskService.markCompleted(taskId, response);
            log.info("[getCaptureStatus][task {} metadata written, files={}]", taskId, response.getFiles().size());
        } catch (Exception e) {
            captureTaskService.markFailed(taskId, "metadata write failed: " + e.getMessage());
            throw e;
        }
    }
}
