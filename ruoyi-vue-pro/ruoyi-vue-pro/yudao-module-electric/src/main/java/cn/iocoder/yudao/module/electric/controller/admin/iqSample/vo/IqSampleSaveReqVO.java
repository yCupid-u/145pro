package cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo;

import com.alibaba.excel.annotation.ExcelProperty;
import io.swagger.v3.oas.annotations.media.Schema;
import lombok.*;
import java.util.*;
import jakarta.validation.constraints.*;

@Schema(description = "管理后台 - IQ样本新增/修改 Request VO")
@Data
public class IqSampleSaveReqVO {

    @Schema(description = "IQ样本ID", example = "1024")
    private Long id;

    @Schema(description = "文件存储路径", example = "/path/to/file")
    private String path;

    @Schema(description = "文件名", example = "sample_file.iq")
    private String fileName;

//    @Schema(description = "信号类型", example = "datagram")
//    private String signalType;

    @Schema(description = "样本状态")

    private Integer status;

//    @Schema(description = "采样时间(秒)")
//    private Double sampleTime;

    @Schema(description = "样本长度")
    private Double sampleLength;

    @Schema(description = "传输介质", example = "net")
    @NotEmpty(message = "传输介质不能为空")
    private String medium;

    @Schema(description = "信号是否注入")
    @ExcelProperty("信号是否注入")
    private String signalInject;


    @Schema(description = "采样率(Hz)")
    private Double sampleRate;

    @Schema(description = "中心频率(Hz)")
    private Double centerFrequency;

    @Schema(description = "带宽(Hz)")
    private Double bandwidth;

    @Schema(description = "信号结构描述")
    private String signalStructure;

    @Schema(description = "参考电平")
    private Double referenceLevel;

    @Schema(description = "比例因子")
    private Double scaleFactor;

    @Schema(description = "信号类型", example = "数据报文信号")
    private String signalType;

    @Schema(description = "信号特殊类型", example = "特殊信号分类")
    private String signalSpecialType;

}
