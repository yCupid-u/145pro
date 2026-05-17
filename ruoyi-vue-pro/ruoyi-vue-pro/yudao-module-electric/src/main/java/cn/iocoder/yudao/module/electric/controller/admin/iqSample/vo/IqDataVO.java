package cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

@Schema(description = "管理后台 - IQ 数据可视化VO")
@Data
@NoArgsConstructor
@AllArgsConstructor
public class IqDataVO {

    @Schema(description = "I路数据", requiredMode = Schema.RequiredMode.REQUIRED)
    // 【修正】字段名遵循Java小驼峰命名规范
    private float[] idata;

    @Schema(description = "Q路数据", requiredMode = Schema.RequiredMode.REQUIRED)
    // 【修正】字段名遵循Java小驼峰命名规范
    private float[] qdata;

    @Schema(description = "FFT幅度(dB)", requiredMode = Schema.RequiredMode.REQUIRED)
    private float[] fftMagnitudeDb;

    @Schema(description = "下一个数据块的文件偏移量", requiredMode = Schema.RequiredMode.REQUIRED, example = "16384")
    private long nextOffset;

    @Schema(description = "是否已到达文件末尾", requiredMode = Schema.RequiredMode.REQUIRED, example = "false")
    private boolean isEndOfFile;

    /**
     * 用于文件结束时构造的特殊构造函数
     * @param isEndOfFile 是否结束
     */
    public IqDataVO(boolean isEndOfFile) {
        this.isEndOfFile = isEndOfFile;
        this.nextOffset = -1;
    }

    /**
     * 内部类，用于临时存储I/Q样本对
     */
    @Data
    @AllArgsConstructor
    public static class Samples {
        private float[] idata;
        private float[] qdata;
    }
}
