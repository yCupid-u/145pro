package cn.iocoder.yudao.module.iot.controller.admin.iqdata.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;

import java.time.LocalDateTime;

@Schema(description = "管理后台 - IQ数据 Response VO")
@Data
public class IqDataRespVO {

    @Schema(description = "编号", required = true, example = "1024")
    private Long id;

    @Schema(description = "文件路径", required = true, example = "/data/iq/1.bin")
    private String filePath;

    @Schema(description = "文件名", required = true, example = "1.bin")
    private String fileName;

    @Schema(description = "文件大小", required = true, example = "1024")
    private Long fileSize;

    @Schema(description = "创建时间", required = true)
    private LocalDateTime createTime;

}

