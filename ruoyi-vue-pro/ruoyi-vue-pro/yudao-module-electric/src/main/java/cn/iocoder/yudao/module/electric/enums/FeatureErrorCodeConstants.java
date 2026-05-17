package cn.iocoder.yudao.module.electric.enums;

import cn.iocoder.yudao.framework.common.exception.ErrorCode;

/**
 * Electric 模块的错误码枚举
 *
 * electric 模块的错误码区间为 [1-002-003-000 ~ 1-002-003-999]
 */
public interface FeatureErrorCodeConstants {

    ErrorCode SAMPLE_NOT_EXISTS = new ErrorCode(1_002_003_001, "样本不存在");
    ErrorCode PYTHON_SERVICE_INVOKE_FAILED = new ErrorCode(1_002_003_002, "调用Python特征计算服务失败");
    ErrorCode PYTHON_SERVICE_ERROR = new ErrorCode(1_002_003_003, "Python服务返回错误或空内容");

}
