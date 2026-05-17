package cn.iocoder.yudao.module.electric.service.python.dto;

import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.Data;

import java.util.List;

@Data
public class PythonCaptureStatusRespDTO {

    @JsonProperty("task_id")
    private String taskId;

    private String status;

    private int progress;

    private String message;

    private List<FileMetadata> files;

    @JsonProperty("sample_rate")
    private Double sampleRate;

    @JsonProperty("scale_factor")
    private Double scaleFactor;

    @Data
    public static class FileMetadata {

        @JsonProperty("file_path")
        private String filePath;

        @JsonProperty("file_size")
        private Long fileSize;

        @JsonProperty("sample_count")
        private Integer sampleCount;
    }
}
