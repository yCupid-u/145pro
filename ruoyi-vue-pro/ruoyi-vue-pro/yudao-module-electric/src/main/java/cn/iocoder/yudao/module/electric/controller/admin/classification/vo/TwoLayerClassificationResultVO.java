package cn.iocoder.yudao.module.electric.controller.admin.classification.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.ArrayList;
import java.util.List;

/**
 * 管理后台 - 第一层分类结果响应VO
 * 用于封装调用第一层Python模型后返回的结果。
 */
@Schema(description = "管理后台 - 第一层分类结果响应VO")
@Data
public class TwoLayerClassificationResultVO {

    @Schema(description = "任务ID，用于异步查询进度")
    private String taskId;

    @Schema(description = "第一层分类结果列表")
    private List<Layer1ResultItem> layer1Results = new ArrayList<>();

    /**
     * 内部类，定义第一层单个文件的结果
     */
    @Data
    @AllArgsConstructor
    @NoArgsConstructor
    public static class Layer1ResultItem {
        @Schema(description = "IQ样本ID", requiredMode = Schema.RequiredMode.REQUIRED)
        private Long id;

        @Schema(description = "文件名", requiredMode = Schema.RequiredMode.REQUIRED)
        private String fileName;

        @Schema(description = "识别出的线缆类型", requiredMode = Schema.RequiredMode.REQUIRED)
        private String cableType;

        @Schema(description = "置信度", requiredMode = Schema.RequiredMode.REQUIRED)
        private Float confidence;
    }

    /**
     * 辅助方法，方便Service层添加结果
     * @param id 样本ID
     * @param fileName 文件名
     * @param cableType 线缆类型
     * @param confidence 置信度
     */
    public void addLayer1Result(Long id, String fileName, String cableType, Float confidence) {
        this.layer1Results.add(new Layer1ResultItem(id, fileName, cableType, confidence));
    }
}


