package cn.iocoder.yudao.module.electric.service.python.dto;

import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.Data;

@Data
public class PythonCaptureTaskRespDTO {

    private String status;

    private String message;

    @JsonProperty("task_id")
    private String taskId;
}
