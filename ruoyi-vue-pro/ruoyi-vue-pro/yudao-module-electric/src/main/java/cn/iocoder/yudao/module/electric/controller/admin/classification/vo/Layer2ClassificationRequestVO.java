package cn.iocoder.yudao.module.electric.controller.admin.classification.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotEmpty;
import lombok.Data;

import java.util.List;

@Schema(description = "管理后台 - 第二层分类请求 VO")
@Data
public class Layer2ClassificationRequestVO {

    @Schema(description = "样本ID列表", requiredMode = Schema.RequiredMode.REQUIRED, example = "[1024, 2048]")
    @NotEmpty(message = "样本ID列表不能为空")
    private List<Long> ids;

    @Schema(description = "与样本ID一一对应的信号特殊类型列表", example = "[\"type1\", \"type2\"]")
    private List<String> signalSpecialTypes; // --- 【核心修正】: 修改为 List<String> ---

}
