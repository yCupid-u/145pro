
// 文件路径: src/main/java/cn/iocoder/yudao/module/denoising/controller/admin/capture/vo/RigolCaptureReqVO.java
package cn.iocoder.yudao.module.denoising.controller.admin.capture.vo;

import com.fasterxml.jackson.annotation.JsonProperty;
import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;

import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import java.util.List;

@Schema(description = "管理后台 - 从Rigol示波器采集波形 Request VO")
@Data
public class RigolCaptureReqVO {

    @Schema(description = "采集通道列表", requiredMode = Schema.RequiredMode.REQUIRED, example = "[1, 2]")
    @NotEmpty(message = "采集通道不能为空")
    private List<Integer> channel;

    @Schema(description = "采集深度", requiredMode = Schema.RequiredMode.REQUIRED, example = "100k")
    @NotEmpty(message = "采集深度不能为空")
    @JsonProperty("sample_depth") // 匹配Python API
    private String sampleDepth;

    @Schema(description = "采样率 (Hz)", requiredMode = Schema.RequiredMode.REQUIRED, example = "250000000")
    @NotNull(message = "采样率不能为空")
    @JsonProperty("sample_rate") // 匹配Python API
    private Double sampleRate;

    @Schema(description = "保存波形数据的文件名", requiredMode = Schema.RequiredMode.REQUIRED, example = "rigol_waveform")
    @NotEmpty(message = "文件名不能为空")
    private String filename;

    // 以下字段用于数据入库，从前端表单获取
    @JsonProperty("signal_type")
    @Schema(description = "信号类型", example = "数据报文信号")
    private String signalType;

    @Schema(description = "传输介质", example = "被复线")
    private String medium;

    @JsonProperty("signal_param_value")
    @Schema(description = "信号特定参数值", example = "{\"baudrate\": 9600}")
    private String signalParamValue;
}
