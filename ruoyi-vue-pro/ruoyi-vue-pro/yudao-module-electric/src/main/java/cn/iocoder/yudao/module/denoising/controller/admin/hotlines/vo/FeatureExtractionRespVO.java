package cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo;

import com.fasterxml.jackson.annotation.JsonProperty;
import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;
import java.util.List;

@Schema(description = "管理后台 - 特征提取分析响应")
@Data
public class FeatureExtractionRespVO {

    @Schema(description = "状态", requiredMode = Schema.RequiredMode.REQUIRED, example = "success")
    private String status;

    @Schema(description = "消息", requiredMode = Schema.RequiredMode.REQUIRED, example = "特征提取完成")
    private String message;

    @Schema(description = "模型类型", requiredMode = Schema.RequiredMode.REQUIRED, example = "serial")
    private String modelType;

    @Schema(description = "分析结果数据")
    private FeatureExtractionResultVO result;

    /**
     * 嵌套的分析结果对象，与 Python API 的 'result' 字段对应
     */
    @Data
    public static class FeatureExtractionResultVO {

        @JsonProperty("input_signal")
        private SignalDataVO inputSignal;

        @JsonProperty("extracted_feature")
        private SignalDataVO extractedFeature;

        @JsonProperty("original_signal")
        private SignalDataVO originalSignal;

        @JsonProperty("heatmap_curve")
        private SignalDataVO heatmapCurve;

        @JsonProperty("metrics")
        private MetricsComparisonVO metrics;
    }

    /**
     * 信号数据对象
     */
    @Data
    public static class SignalDataVO {
        private List<Double> data;
        private int length;
    }

    /**
     * 指标对比对象
     */
    @Data
    public static class MetricsComparisonVO {
        private MetricsDataVO before;
        private MetricsDataVO after;
    }

    /**
     * 单个指标数据对象
     */
    @Data
    public static class MetricsDataVO {
        private double snr;
        private double mse;
        private double psnr;
        @JsonProperty("si_sdr")
        private double siSdr;
    }
}
