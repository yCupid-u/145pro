package cn.iocoder.yudao.module.electric.controller.admin.ai.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;

import java.util.List;

@Schema(description = "管理后台 - IQ 样本索引 Request VO")
@Data
public class ElectricAiIndexSamplesReqVO {

    @Schema(description = "要索引的样本编号，不传则索引全部")
    private List<Long> sampleIds;

    @Schema(description = "是否把关键特征一起写入向量库", example = "true")
    private Boolean includeFeatures;
}
