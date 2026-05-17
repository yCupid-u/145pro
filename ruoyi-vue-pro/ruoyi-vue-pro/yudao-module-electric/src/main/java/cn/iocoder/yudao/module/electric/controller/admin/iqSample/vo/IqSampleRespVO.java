package cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.*;
import java.util.*;
import org.springframework.format.annotation.DateTimeFormat;
import java.time.LocalDateTime;
import com.alibaba.excel.annotation.*;

@Schema(description = "管理后台 - IQ样本 Response VO")
@Data
@ExcelIgnoreUnannotated
public class IqSampleRespVO {

    @Schema(description = "IQ样本ID", requiredMode = Schema.RequiredMode.REQUIRED, example = "25232")
    @ExcelProperty("IQ样本ID")
    private Long id;

    @Schema(description = "文件存储路径")
    @ExcelProperty("文件存储路径")
    private String path;

    @Schema(description = "文件名", example = "张三")
    @ExcelProperty("文件名")
    private String fileName;

//    @Schema(description = "信号类型", example = "2")
//    @ExcelProperty("信号类型")
//    private String signalType;

    @Schema(description = "样本状态", requiredMode = Schema.RequiredMode.REQUIRED, example = "2")
    @ExcelProperty("样本状态")
    private Integer status;



    @Schema(description = "样本长度")
    @ExcelProperty("样本长度")
    private Integer samplesPerCapture;

    @Schema(description = "传输介质")
    @ExcelProperty("传输介质")
    private String medium;

    @Schema(description = "采样率(Hz)")
    @ExcelProperty("采样率(Hz)")
    private Double sampleRate;

    @Schema(description = "中心频率(Hz)")
    @ExcelProperty("中心频率(Hz)")
    private Double centerFrequency;

    @Schema(description = "带宽(Hz)")
    @ExcelProperty("带宽(Hz)")
    private Double bandwidth;

    @Schema(description = "信号是否注入")
    @ExcelProperty("信号是否注入")
    private String signalInject;

    @Schema(description = "参考电平")
    @ExcelProperty("参考电平")
    private Double referenceLevel;

    @Schema(description = "比例因子")
    @ExcelProperty("比例因子")
    private Double scaleFactor;

    @Schema(description = "信号类型")
    @ExcelProperty("信号类型")
    private String signalType;

    @Schema(description = "信号特殊类型")
    @ExcelProperty("信号特殊类型")
    private String signalSpecialType;

    @Schema(description = "创建时间", requiredMode = Schema.RequiredMode.REQUIRED)
    @ExcelProperty("创建时间")
    private LocalDateTime createTime;

}