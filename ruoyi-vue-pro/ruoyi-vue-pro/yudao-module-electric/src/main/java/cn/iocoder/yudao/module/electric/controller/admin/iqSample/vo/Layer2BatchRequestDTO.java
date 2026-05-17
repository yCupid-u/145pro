package cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo;// 例如，放在 cn.iocoder.yudao.module.electric.controller.admin.classification.vo 包下
import lombok.Data;

import java.util.List;

@Data
public class Layer2BatchRequestDTO {


    private List<Long> ids;

    // 这个字段可能不是必须的，取决于前端是否总是传递它
    // 如果Python服务要求每个id都有一个type，那么前端必须确保这一点
    private String signalSpecialType;

}