
// ========== 文件 2: 新增请求VO ==========
// 文件路径: src/main/java/cn/iocoder/yudao/module/denoising/controller/admin/capture/vo/CsvCaptureTaskCreateReqVO.java
package cn.iocoder.yudao.module.denoising.controller.admin.capture.vo;

import com.fasterxml.jackson.annotation.JsonProperty;
import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

@Schema(description = "管理后台 - CSV采集任务创建 Request VO")
@Data
public class CsvCaptureTaskCreateReqVO {

    @Schema(description = "原始CSV文件名", requiredMode = Schema.RequiredMode.REQUIRED, example = "my_capture_01")
    @NotEmpty(message = "文件名不能为空")
    @JsonProperty("file_name")
    private String fileName;

    @Schema(description = "信号类型", example = "数据报文信号")
    @JsonProperty("signal_type")
    private String signalType;

    @Schema(description = "传输介质", example = "被复线")
    @JsonProperty("medium")
    private String medium;

    @Schema(description = "采样率 (Hz)", requiredMode = Schema.RequiredMode.REQUIRED, example = "50000000")
    @NotNull(message = "采样率不能为空")
    @JsonProperty("sample_rate")
    private Double sampleRate;

    @Schema(description = "存储深度 (点数)", requiredMode = Schema.RequiredMode.REQUIRED, example = "10240")
    @NotNull(message = "存储深度不能为空")
    @JsonProperty("storage_depth")
    private Integer storageDepth; // 对应前端的 sample_length

    @Schema(description = "存储通道", example = "Channel 1")
    @JsonProperty("storage_channel")
    private String storageChannel; // 这是一个新参数，Python端需要能处理

    @Schema(description = "信号特定参数值", example = "{\"freq\": \"10MHz\", \"power\": \"-20dBm\"}")
    @JsonProperty("signal_param_value")
    private String signalParamValue;

}
