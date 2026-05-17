package cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;

import java.util.List;
import java.util.Map;

@Schema(description = "管理后台 - Grad-CAM 分析响应")
@Data
public class GradCAMAnalyzeRespVO {

    @Schema(description = "状态", example = "success")
    private String status;

    @Schema(description = "消息", example = "serial模型Grad-CAM分析完成")
    private String message;

    @Schema(description = "模型类型", example = "serial")
    private String modelType;

    @Schema(description = "分析结果")
    private GradCAMResult result; // 对应Python的GradCAMResult

    @Schema(description = "信号数据")
    @Data
    public static class SignalData {
        @Schema(description = "数据列表")
        private List<Double> data;
        @Schema(description = "数据长度")
        private Integer length;
    }

    @Schema(description = "Grad-CAM 分析结果详情")
    @Data
    public static class GradCAMResult {
        @Schema(description = "输入信号数据")
        private SignalData input_signal;
        @Schema(description = "原始信号数据")
        private SignalData original_signal;
        @Schema(description = "CAM曲线数据")
        private SignalData cam_curve;
    }
}