package cn.iocoder.yudao.module.electric.api.capture.dto;

import lombok.Data;
import jakarta.validation.constraints.NotNull;

@Data
public class CaptureStartReqDTO {

    private Double centerFreq;

    private Integer decimation;

    private Double bandwidth;

    private Long samplesPerCapture;

    private Integer referenceLevel;

    private String filename;

}