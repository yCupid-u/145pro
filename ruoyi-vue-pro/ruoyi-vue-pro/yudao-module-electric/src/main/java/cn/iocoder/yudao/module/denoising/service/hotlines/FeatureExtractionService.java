// 文件 3: service/hotlines/FeatureExtractionService.java
// 说明: 定义特征提取的服务接口。
package cn.iocoder.yudao.module.denoising.service.hotlines;

import cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo.FeatureExtractionReqVO;
import cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo.FeatureExtractionRespVO;
import jakarta.validation.Valid;

public interface FeatureExtractionService {

    /**
     * 调用 Python 服务进行特征提取分析
     *
     * @param reqVO 分析请求
     * @return 分析结果
     */
    FeatureExtractionRespVO analyzeFeatureExtraction(@Valid FeatureExtractionReqVO reqVO);
}