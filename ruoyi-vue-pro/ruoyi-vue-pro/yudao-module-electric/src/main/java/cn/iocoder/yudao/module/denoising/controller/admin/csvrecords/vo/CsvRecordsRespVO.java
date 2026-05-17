package cn.iocoder.yudao.module.denoising.controller.admin.csvrecords.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.*;
import java.util.*;
import org.springframework.format.annotation.DateTimeFormat;
import java.time.LocalDateTime;
import com.alibaba.excel.annotation.*;

import static cn.iocoder.yudao.framework.common.util.date.DateUtils.FORMAT_YEAR_MONTH_DAY_HOUR_MINUTE_SECOND;

@Schema(description = "管理后台 - 包含带噪和纯净信号的CSV文件记录 Response VO")
@Data
@ExcelIgnoreUnannotated
public class CsvRecordsRespVO {

    @Schema(description = "主键ID", requiredMode = Schema.RequiredMode.REQUIRED, example = "4151")
    @ExcelProperty("主键ID")
    private Integer id;

    @Schema(description = "原始CSV文件名", requiredMode = Schema.RequiredMode.REQUIRED, example = "李四")
    @ExcelProperty("原始CSV文件名")
    private String fileName;

    @Schema(description = "CSV文件的完整存储路径", requiredMode = Schema.RequiredMode.REQUIRED)
    @ExcelProperty("CSV文件的完整存储路径")
    private String csvFilePath;

    @Schema(description = "信号类型 (例如：数据报文信号)", example = "1")
    @ExcelProperty("信号类型 (例如：数据报文信号)")
    private String signalType;

    @Schema(description = "传输介质 (例如：被复线)")
    @ExcelProperty("传输介质 (例如：被复线)")
    private String medium;

    @Schema(description = "采样率 (Hz)")
    @ExcelProperty("采样率 (Hz)")
    private Double sampleRate;

    @Schema(description = "样本长度 (点数)")
    @ExcelProperty("样本长度 (点数)")
    private Integer sampleLength;

    @Schema(description = "信号特定参数值")
    @ExcelProperty("信号特定参数值")
    private String signalParamValue;

    @Schema(description = "记录处理时间")
    @ExcelProperty("记录处理时间")
    private LocalDateTime processedAt;

    @Schema(description = "创建时间", requiredMode = Schema.RequiredMode.REQUIRED)
    @ExcelProperty("创建时间")
    private LocalDateTime createTime;

}