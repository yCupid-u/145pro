package cn.iocoder.yudao.module.denoising.service.hotlines; // 包名变更

import cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo.GradCAMAnalyzeReqVO; // 引入变更后的VO包
import cn.iocoder.yudao.module.denoising.controller.admin.hotlines.vo.GradCAMAnalyzeRespVO; // 引入变更后的VO包
import jakarta.validation.Valid;

/**
 * 热线相关服务接口 (包含 Grad-CAM 分析)
 */
public interface GradCAMService {

    /**
     * 调用 Python 服务进行 Grad-CAM 分析
     *
     * @param reqVO 分析请求
     * @return 分析结果
     */
    GradCAMAnalyzeRespVO analyzeGradCAM(@Valid GradCAMAnalyzeReqVO reqVO);
}