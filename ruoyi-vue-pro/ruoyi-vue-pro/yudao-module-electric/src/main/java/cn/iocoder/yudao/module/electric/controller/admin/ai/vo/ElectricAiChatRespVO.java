package cn.iocoder.yudao.module.electric.controller.admin.ai.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

@Schema(description = "管理后台 - 电磁 AI 对话 Response VO")
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class ElectricAiChatRespVO {

    @Schema(description = "AI 回答")
    private String answer;

    @Schema(description = "命中的知识片段")
    private List<Source> sources;

    @Schema(description = "是否启用 MCP 外部工具")
    private Boolean mcpEnabled;

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class Source {
        @Schema(description = "来源标识")
        private String source;

        @Schema(description = "片段类型")
        private String segmentType;

        @Schema(description = "相似度分数")
        private Double score;

        @Schema(description = "片段内容")
        private String content;
    }
}
