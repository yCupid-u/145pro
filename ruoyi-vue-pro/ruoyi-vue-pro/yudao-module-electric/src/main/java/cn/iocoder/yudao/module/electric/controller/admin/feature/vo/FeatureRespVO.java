// ========== 1. Controller 层 ==========
// 文件路径: yudao-module-feature-biz/src/main/java/cn/iocoder/yudao/module/feature/controller/admin/vo/FeatureRespVO.java
package cn.iocoder.yudao.module.electric.controller.admin.feature.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Builder;
import lombok.Data;
import java.util.List;
import java.util.Map;

@Schema(description = "管理后台 - 特征计算响应 VO")
@Data
@Builder
public class FeatureRespVO {
    @Schema(description = "处理消息", required = true, example = "特征提取成功")
    private String message;
    @Schema(description = "特征数据，key为特征名，value为数据列表")
    private Map<String, List<Double>> features;
}