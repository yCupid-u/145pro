// 文件路径: src/main/java/cn/iocoder/yudao/module/denoising/controller/admin/capture/vo/RigolConnectReqVO.java
package cn.iocoder.yudao.module.denoising.controller.admin.capture.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;
import jakarta.validation.constraints.NotEmpty;

@Schema(description = "管理后台 - 连接Rigol示波器 Request VO")
@Data
public class RigolConnectReqVO {
    @Schema(description = "示波器设备的VISA资源地址", requiredMode = Schema.RequiredMode.REQUIRED, example = "TCPIP0::192.168.1.10::INSTR")
    @NotEmpty(message = "IP地址不能为空")
    private String ip;
}

// ====================================================================================================
