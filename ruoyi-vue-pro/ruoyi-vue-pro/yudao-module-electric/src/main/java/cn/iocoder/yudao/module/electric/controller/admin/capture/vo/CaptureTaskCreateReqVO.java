package cn.iocoder.yudao.module.electric.controller.admin.capture.vo;

import com.fasterxml.jackson.annotation.JsonProperty;
import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;

import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

@Schema(description = "管理后台 - 发起采集任务创建 Request VO")
@Data
public class CaptureTaskCreateReqVO {

    @Schema(description = "中心频率 (Hz)", required = true, example = "10000000")
    @NotNull(message = "中心频率不能为空")
    @JsonProperty("center_freq")
    private double centerFreq;

    @Schema(description = "采样率 (Hz)", required = true, example = "50000000")
    @NotNull(message = "采样率不能为空")
    @JsonProperty("sample_rate")
    private Double sampleRate;

    @Schema(description = "带宽 (Hz)", required = true, example = "5000000")
    @NotNull(message = "带宽不能为空")
    private double bandwidth;

    @Schema(description = "采集时长 (秒)", required = true, example = "10")
    @NotNull(message = "采集时长不能为空")
    @JsonProperty("duration_s")
    private double durationS;

    @Schema(description = "参考电平 (dBm)", required = true, example = "-25")
    @NotNull(message = "参考电平不能为空")
    @JsonProperty("reference_level")
    private double referenceLevel;

    @Schema(description = "文件名", required = true, example = "capture_test")
    @NotEmpty(message = "文件名不能为空")
    private String filename;

    @Schema(description = "信号传输介质", required = true, example = "net")
    @NotEmpty(message = "信号传输介质不能为空")
    private String medium;

    @Schema(description = "信号类型", required = true, example = "数据报文信号")
    @NotEmpty(message = "信号类型不能为空")
    @JsonProperty("signal_type")
    private String signalType;

    @Schema(description = "信号特殊类型", example = "特殊信号分类")
    @JsonProperty("signal_special_type")
    private String signalSpecialType;



    @Schema(description = "信号注入方式", example = "传导注入")
    @JsonProperty("signal_inject")
    private String signalInject;
}

