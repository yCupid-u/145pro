package cn.iocoder.yudao.module.denoising.enums;
import cn.iocoder.yudao.framework.common.exception.ErrorCode;

public interface ErrorCodeConstants {

    ErrorCode CSV_RECORDS_NOT_EXISTS = new ErrorCode(999, "包含带噪和纯净信号的CSV文件记录不存在");

    ErrorCode GRAD_CAM_ANALYZE_FAILED = new ErrorCode(1002000000, "Grad-CAM 分析失败: {}");

    ErrorCode FEATURE_EXTRACTION_ANALYZE_FAILED = new ErrorCode(1002000001, "特征提取分析失败: {}");
}
