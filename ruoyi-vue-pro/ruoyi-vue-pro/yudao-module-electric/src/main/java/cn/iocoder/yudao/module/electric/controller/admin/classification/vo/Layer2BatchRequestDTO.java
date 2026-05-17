package cn.iocoder.yudao.module.electric.controller.admin.classification.vo;

import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import lombok.Data;
import io.swagger.v3.oas.annotations.media.Schema;

import java.util.List;

@Schema(description = "管理后台 - 第二层批量分析请求 DTO")
@Data
public class Layer2BatchRequestDTO {

    @Schema(description = "IQ样本ID列表", requiredMode = Schema.RequiredMode.REQUIRED, example = "[10, 20, 30]")
    @NotEmpty(message = "ID列表不能为空")
    private List<Long> ids;

    @Schema(description = "信号特殊类型列表，与ID列表一一对应", requiredMode = Schema.RequiredMode.REQUIRED, example = "[\"9600\", \"14400\", \"9600\"]")
    @NotNull(message = "信号特殊类型列表不能为空")
    private List<String> signalSpecialTypes; // <-- 【核心修改】从单个String改为List<String>，并重命名为复数

}
