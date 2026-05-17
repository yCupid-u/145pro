package cn.iocoder.yudao.module.denoising.controller.admin.hotlines;

import cn.iocoder.yudao.framework.common.pojo.CommonResult;
import cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo.GradCAMAnalyzeReqVO; // 引入VO
import cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo.GradCAMAnalyzeRespVO; // 引入VO
import cn.iocoder.yudao.module.denoising.service.hotlines.GradCAMService; // 引入Service
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.annotation.Resource;
import jakarta.validation.Valid;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import static cn.iocoder.yudao.framework.common.pojo.CommonResult.success;

@Tag(name = "管理后台 - 热线分析 (Grad-CAM)") // 标签名称更新
@RestController
@RequestMapping("/denoising/hotlines") // 新的热线模块请求路径
@Validated
public class GradCAMController {

    @Resource
    private GradCAMService gradCAMService; // 注入 HotlinesService

    @PostMapping("/grad-cam/analyze") // 接口路径
    @Operation(summary = "调用Grad-CAM工具函数生成信号热力图")
    @PreAuthorize("@ss.hasPermission('denoising:hotlines:grad-cam-analyze')") // 权限名更新
    public CommonResult<GradCAMAnalyzeRespVO> analyzeGradCAM(@Valid @RequestBody GradCAMAnalyzeReqVO reqVO) {
        return success(gradCAMService.analyzeGradCAM(reqVO));
    }
}