package cn.iocoder.yudao.module.electric.service.classification;

import cn.iocoder.yudao.module.electric.controller.admin.classification.vo.Layer2ResultVO;
import cn.iocoder.yudao.module.electric.controller.admin.classification.vo.TwoLayerClassificationResultVO;

import java.util.List;

/**
 * IQ样本智能分类 Service 接口
 *
 * @author 芋道源码
 */
public interface ClassificationService {

    /**
     * 对指定的多个IQ样本执行第一层分类
     *
     * @param ids 样本ID列表
     * @return 分类结果
     */
    TwoLayerClassificationResultVO performLayer1Classification(List<Long> ids);

    /**
     * 对串行线样本进行第二层分类（波特率）
     *
     * @param ids 样本ID列表
     * @param signalSpecialTypes 信号特殊类型列表
     * @return 第二层分析结果
     */
    Layer2ResultVO performBaudRateClassification(List<Long> ids, List<String> signalSpecialTypes);

    /**
     * 对网线样本进行第二层分类（协议）
     *
     * @param ids 样本ID列表
     * @param signalSpecialTypes 信号特殊类型列表
     * @return 第二层分析结果
     */
    Layer2ResultVO performNetworkProtocolClassification(List<Long> ids, List<String> signalSpecialTypes);

    /**
     * 对VGA样本进行第二层分类
     *
     * @param ids 样本ID列表
     * @param signalSpecialTypes 信号特殊类型列表
     * @return 第二层分析结果
     */
    Layer2ResultVO performVgaClassification(List<Long> ids, List<String> signalSpecialTypes);

    /**
     * 对被复线样本进行第二层分类
     *
     * @param ids 样本ID列表
     * @param signalSpecialTypes 信号特殊类型列表
     * @return 第二层分析结果
     */
    Layer2ResultVO performTwistedPairClassification(List<Long> ids, List<String> signalSpecialTypes);

}
