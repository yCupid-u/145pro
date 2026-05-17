package cn.iocoder.yudao.module.denoising.controller.admin.csvrecords.vo;

import lombok.*;
import java.util.*;
import io.swagger.v3.oas.annotations.media.Schema;
import cn.iocoder.yudao.framework.common.pojo.PageParam;
import org.springframework.format.annotation.DateTimeFormat;
import java.time.LocalDateTime;

import static cn.iocoder.yudao.framework.common.util.date.DateUtils.FORMAT_YEAR_MONTH_DAY_HOUR_MINUTE_SECOND;

@Schema(description = "管理后台 - 包含带噪和纯净信号的CSV文件记录分页 Request VO")
@Data
@EqualsAndHashCode(callSuper = true)
@ToString(callSuper = true)
public class CsvRecordsPageReqVO extends PageParam {

    @Schema(description = "原始CSV文件名", example = "李四")
    private String fileName;

    @Schema(description = "CSV文件的完整存储路径")
    private String csvFilePath;

    @Schema(description = "信号类型 (例如：数据报文信号)", example = "1")
    private String signalType;

    @Schema(description = "传输介质 (例如：被复线)")
    private String medium;

    @Schema(description = "采样率 (Hz)")
    private Double sampleRate;

    @Schema(description = "样本长度 (点数)")
    private Integer sampleLength;

    @Schema(description = "信号特定参数值")
    private String signalParamValue;

    @Schema(description = "创建时间")
    @DateTimeFormat(pattern = FORMAT_YEAR_MONTH_DAY_HOUR_MINUTE_SECOND)
    private LocalDateTime[] createTime;

}