package cn.iocoder.yudao.module.electric.service.feature;

import cn.iocoder.yudao.module.electric.controller.admin.feature.vo.FeatureRespVO;

/**
 * 特征分析服务接口
 */
public interface FeatureService {

    /**
     * 计算指定样本的全部13个特征
     *
     * @param sampleId 样本ID
     * @return 包含所有特征数据的VO
     */
    FeatureRespVO calculateAllFeaturesForSample(Long sampleId);

    /**
     * 计算指定样本的3个关键特征
     *
     * @param sampleId 样本ID
     * @return 包含关键特征数据的VO
     */
    FeatureRespVO calculateKeyFeaturesForSample(Long sampleId);

}
