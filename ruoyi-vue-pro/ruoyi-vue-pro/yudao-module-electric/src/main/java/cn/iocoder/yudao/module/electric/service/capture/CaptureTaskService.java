package cn.iocoder.yudao.module.electric.service.capture;

import cn.iocoder.yudao.module.electric.controller.admin.capture.vo.CaptureTaskCreateReqVO;
import cn.iocoder.yudao.module.electric.dal.dataobject.capture.CaptureTaskDO;
import cn.iocoder.yudao.module.electric.service.python.dto.PythonCaptureStatusRespDTO;

public interface CaptureTaskService {

    void createAcceptedTask(String taskId, CaptureTaskCreateReqVO reqVO, String message);

    CaptureTaskDO getTask(String taskId);

    CaptureTaskCreateReqVO getRequestPayload(String taskId);

    void markRunning(String taskId, PythonCaptureStatusRespDTO statusRespDTO);

    void markCompleted(String taskId, PythonCaptureStatusRespDTO statusRespDTO);

    void markStopped(String taskId, String message);

    void markFailed(String taskId, String message);
}
