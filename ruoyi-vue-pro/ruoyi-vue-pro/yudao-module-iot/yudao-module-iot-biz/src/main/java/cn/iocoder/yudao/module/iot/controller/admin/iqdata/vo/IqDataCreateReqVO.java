package cn.iocoder.yudao.module.iot.controller.admin.iqdata.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;

import javax.validation.constraints.NotNull;

@Schema(description = "管理后台 - IQ数据创建 Request VO")
@Data
public class IqDataCreateReqVO {

    @Schema(description = "文件路径", required = true, example = "/data/iq/1.bin")
    @NotNull(message = "文件路径不能为空")
    private String filePath;

    @Schema(description = "文件名", required = true, example = "1.bin")
    @NotNull(message = "文件名不能为空")
    private String fileName;

    @Schema(description = "文件大小", required = true, example = "1024")
    @NotNull(message = "文件大小不能为空")
    private Long fileSize;

}

