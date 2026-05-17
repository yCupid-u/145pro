package cn.iocoder.yudao.module.electric.controller.admin.feature;

import cn.iocoder.yudao.framework.common.pojo.CommonResult;
import cn.iocoder.yudao.module.electric.controller.admin.feature.vo.FeatureRespVO;
import cn.iocoder.yudao.module.electric.service.feature.FeatureService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import static cn.iocoder.yudao.framework.common.pojo.CommonResult.success;

@Tag(name = "管理后台 - 特征分析")
@RestController
@RequestMapping("/feature/analysis")
@Validated
public class FeatureController {

    @Resource
    private FeatureService featureService;

    @GetMapping("/calculate")
    @Operation(summary = "计算指定样本的全部13个特征数据")
    @Parameter(name = "sampleId", description = "样本编号", required = true, example = "1024")
    public CommonResult<FeatureRespVO> calculateAllFeatures(@RequestParam("sampleId") Long sampleId) {
        FeatureRespVO result = featureService.calculateAllFeaturesForSample(sampleId);
        return success(result);
    }

    @GetMapping("/calculate-key")
    @Operation(summary = "计算指定样本的关键3个特征数据")
    @Parameter(name = "sampleId", description = "样本编号", required = true, example = "1024")
    public CommonResult<FeatureRespVO> calculateKeyFeatures(@RequestParam("sampleId") Long sampleId) {
        FeatureRespVO result = featureService.calculateKeyFeaturesForSample(sampleId);
        return success(result);
    }
}
