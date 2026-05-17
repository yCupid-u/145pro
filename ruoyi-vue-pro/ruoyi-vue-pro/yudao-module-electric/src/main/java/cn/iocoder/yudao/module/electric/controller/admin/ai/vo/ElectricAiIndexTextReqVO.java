package cn.iocoder.yudao.module.electric.controller.admin.ai.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;
import lombok.Data;

@Schema(description = "管理后台 - 文本知识索引 Request VO")
@Data
public class ElectricAiIndexTextReqVO {

    @Schema(description = "标题", requiredMode = Schema.RequiredMode.REQUIRED, example = "串行线缆典型干扰说明")
    @NotBlank(message = "标题不能为空")
    private String title;

    @Schema(description = "文本内容", requiredMode = Schema.RequiredMode.REQUIRED)
    @NotBlank(message = "内容不能为空")
    private String content;

    @Schema(description = "知识分类", example = "manual")
    private String category;
}
