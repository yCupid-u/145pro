package cn.iocoder.yudao.module.electric.controller.admin.classification.vo;

import com.fasterxml.jackson.annotation.JsonProperty;
import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;

@Schema(description = "管理后台 - 第二层智能分析结果 Response VO")
@Data
public class Layer2ResultVO {

    @Schema(description = "返回信息", requiredMode = Schema.RequiredMode.REQUIRED, example = "成功处理 5 个样本。")
    private String message;

    @Schema(description = "【兼容字段】分析结果图表的URL链接", example = "http://localhost:5000/outputs/result.svg")
    @JsonProperty("svg_url") // 告诉Jackson将JSON中的svg_url字段映射到这个Java字段
    private String svgUrl;

    @Schema(description = "【核心字段】分析结果图表的Base64编码内容", example = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmci...")
    @JsonProperty("svg_content") // 核心修正：告诉Jackson将JSON中的svg_content字段映射到这个Java字段
    private String svgContent;

}
