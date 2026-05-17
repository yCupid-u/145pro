package cn.iocoder.yudao.module.electric.service.capture;

import cn.iocoder.yudao.module.electric.controller.admin.capture.vo.CaptureTaskCreateReqVO;
import cn.iocoder.yudao.module.electric.dal.dataobject.capture.CaptureTaskDO;
import cn.iocoder.yudao.module.electric.dal.mysql.capture.CaptureTaskMapper;
import cn.iocoder.yudao.module.electric.service.python.dto.PythonCaptureStatusRespDTO;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;

@Slf4j
@Service
public class CaptureTaskServiceImpl implements CaptureTaskService {

    public static final String STATUS_ACCEPTED = "accepted";
    public static final String STATUS_RUNNING = "running";
    public static final String STATUS_COMPLETED = "completed";
    public static final String STATUS_STOPPED = "stopped";
    public static final String STATUS_FAILED = "failed";

    @Resource
    private CaptureTaskMapper captureTaskMapper;

    @Resource
    private ObjectMapper objectMapper;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void createAcceptedTask(String taskId, CaptureTaskCreateReqVO reqVO, String message) {
        CaptureTaskDO task = CaptureTaskDO.builder()
                .taskId(taskId)
                .status(STATUS_ACCEPTED)
                .progress(0)
                .message(message)
                .filename(reqVO.getFilename())
                .medium(reqVO.getMedium())
                .signalType(reqVO.getSignalType())
                .signalSpecialType(reqVO.getSignalSpecialType())
                .requestJson(toJson(reqVO))
                .build();
        captureTaskMapper.insert(task);
    }

    @Override
    public CaptureTaskDO getTask(String taskId) {
        return captureTaskMapper.selectById(taskId);
    }

    @Override
    public CaptureTaskCreateReqVO getRequestPayload(String taskId) {
        CaptureTaskDO task = captureTaskMapper.selectById(taskId);
        if (task == null || task.getRequestJson() == null || task.getRequestJson().isBlank()) {
            return null;
        }
        try {
            return objectMapper.readValue(task.getRequestJson(), CaptureTaskCreateReqVO.class);
        } catch (Exception e) {
            log.error("[capture-task][{}] failed to deserialize request payload", taskId, e);
            return null;
        }
    }

    @Override
    public void markRunning(String taskId, PythonCaptureStatusRespDTO statusRespDTO) {
        CaptureTaskDO update = baseStatusUpdate(taskId, statusRespDTO);
        update.setStatus(normalizeRunningStatus(statusRespDTO.getStatus()));
        captureTaskMapper.updateById(update);
    }

    @Override
    public void markCompleted(String taskId, PythonCaptureStatusRespDTO statusRespDTO) {
        CaptureTaskDO update = baseStatusUpdate(taskId, statusRespDTO);
        update.setStatus(STATUS_COMPLETED);
        update.setProgress(100);
        update.setCompletedTime(LocalDateTime.now());
        update.setFileCount(statusRespDTO.getFiles() == null ? 0 : statusRespDTO.getFiles().size());
        update.setSampleRate(statusRespDTO.getSampleRate());
        update.setScaleFactor(statusRespDTO.getScaleFactor());
        captureTaskMapper.updateById(update);
    }

    @Override
    public void markStopped(String taskId, String message) {
        CaptureTaskDO update = CaptureTaskDO.builder()
                .taskId(taskId)
                .status(STATUS_STOPPED)
                .message(message)
                .completedTime(LocalDateTime.now())
                .build();
        captureTaskMapper.updateById(update);
    }

    @Override
    public void markFailed(String taskId, String message) {
        CaptureTaskDO update = CaptureTaskDO.builder()
                .taskId(taskId)
                .status(STATUS_FAILED)
                .message(message)
                .errorMessage(message)
                .completedTime(LocalDateTime.now())
                .build();
        captureTaskMapper.updateById(update);
    }

    private CaptureTaskDO baseStatusUpdate(String taskId, PythonCaptureStatusRespDTO statusRespDTO) {
        return CaptureTaskDO.builder()
                .taskId(taskId)
                .progress(statusRespDTO.getProgress())
                .message(statusRespDTO.getMessage())
                .build();
    }

    private String normalizeRunningStatus(String pythonStatus) {
        if (pythonStatus == null || pythonStatus.isBlank() || STATUS_ACCEPTED.equals(pythonStatus)) {
            return STATUS_RUNNING;
        }
        return pythonStatus;
    }

    private String toJson(CaptureTaskCreateReqVO reqVO) {
        try {
            return objectMapper.writeValueAsString(reqVO);
        } catch (Exception e) {
            throw new IllegalStateException("Failed to serialize capture request", e);
        }
    }
}
