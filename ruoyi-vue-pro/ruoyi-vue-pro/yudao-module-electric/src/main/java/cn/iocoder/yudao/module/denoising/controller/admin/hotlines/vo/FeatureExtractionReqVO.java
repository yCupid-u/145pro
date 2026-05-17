// 文件 1: controller/admin/hotlines/vo/FeatureExtractionReqVO.java
// 说明: 定义特征提取的请求体，与 GradCAM 的请求结构一致。
package cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;
import lombok.Data;

@Schema(description = "管理后台 - 特征提取分析请求")
@Data
public class FeatureExtractionReqVO {

    @Schema(description = "模型类型", requiredMode = Schema.RequiredMode.REQUIRED, example = "serial")
    @NotBlank(message = "模型类型不能为空")
    private String modelType; // serial, net, bfx, vga

    @Schema(description = "CSV文件路径", requiredMode = Schema.RequiredMode.REQUIRED, example = "/path/to/your/file.csv")
    @NotBlank(message = "文件路径不能为空")
    private String filePath;
}