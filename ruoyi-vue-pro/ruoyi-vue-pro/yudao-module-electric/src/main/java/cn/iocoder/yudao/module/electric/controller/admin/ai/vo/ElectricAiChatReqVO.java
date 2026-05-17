package cn.iocoder.yudao.module.electric.controller.admin.ai.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;
import lombok.Data;

import java.util.List;

@Schema(description = "管理后台 - 电磁 AI 对话 Request VO")
@Data
public class ElectricAiChatReqVO {

    @Schema(description = "用户问题", requiredMode = Schema.RequiredMode.REQUIRED, example = "样本 12 为什么可能是串行线缆干扰？")
    @NotBlank(message = "问题不能为空")
    private String question;

    @Schema(description = "限定检索的样本编号")
    private List<Long> sampleIds;

    @Schema(description = "向量检索返回数量", example = "6")
    private Integer maxResults;

    @Schema(description = "向量检索最低分数", example = "0.45")
    private Double minScore;
}
