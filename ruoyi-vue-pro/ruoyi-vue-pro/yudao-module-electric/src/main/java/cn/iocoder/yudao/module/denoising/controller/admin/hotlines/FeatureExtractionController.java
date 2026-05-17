// 文件 5: controller/admin/hotlines/FeatureExtractionController.java
// 说明: 新的 Controller，用于暴露特征提取的 API 接口。
package cn.iocoder.yudao.module.denoising.controller.admin.hotlines;

import cn.iocoder.yudao.framework.common.pojo.CommonResult;
import cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo.FeatureExtractionReqVO;
import cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo.FeatureExtractionRespVO;
import cn.iocoder.yudao.module.denoising.service.hotlines.FeatureExtractionService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.annotation.Resource;
import jakarta.validation.Valid;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static cn.iocoder.yudao.framework.common.pojo.CommonResult.success;

@Tag(name = "管理后台 - 热线分析 (特征提取)")
@RestController
@RequestMapping("/denoising/hotlines")
@Validated
public class FeatureExtractionController {

    @Resource
    private FeatureExtractionService featureExtractionService;

    @PostMapping("/feature-extraction/extract")
    @Operation(summary = "调用模型对信号进行可解释特征提取（去噪）")
    @PreAuthorize("@ss.hasPermission('denoising:hotlines:feature-extraction-analyze')") // 注意：需要配置新的权限
    public CommonResult<FeatureExtractionRespVO> analyzeFeatureExtraction(@Valid @RequestBody FeatureExtractionReqVO reqVO) {
        return success(featureExtractionService.analyzeFeatureExtraction(reqVO));
    }
}