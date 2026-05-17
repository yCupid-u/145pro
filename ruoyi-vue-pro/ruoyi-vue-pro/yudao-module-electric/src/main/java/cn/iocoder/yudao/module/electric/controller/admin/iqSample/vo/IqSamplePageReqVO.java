package cn.iocoder.yudao.module.electric.controller.admin.iqSample.vo;

import lombok.*;
import java.util.*;
import io.swagger.v3.oas.annotations.media.Schema;
import cn.iocoder.yudao.framework.common.pojo.PageParam;
import org.springframework.format.annotation.DateTimeFormat;
import java.time.LocalDateTime;

import static cn.iocoder.yudao.framework.common.util.date.DateUtils.FORMAT_YEAR_MONTH_DAY_HOUR_MINUTE_SECOND;

@Schema(description = "管理后台 - IQ样本分页 Request VO")
@Data
@EqualsAndHashCode(callSuper = true)
@ToString(callSuper = true)
public class IqSamplePageReqVO extends PageParam {

    @Schema(description = "文件存储路径")
    private String path;

    @Schema(description = "文件名", example = "张三")
    private String fileName;

    @Schema(description = "文件大小 (字节)", example = "1024")
    private  long fileSize;

//    @Schema(description = "信号类型", example = "2")
//    private String signalType;

    @Schema(description = "样本状态", example = "2")
    private Integer status;

//    @Schema(description = "采样时间(秒)")
//    @DateTimeFormat(pattern = FORMAT_YEAR_MONTH_DAY_HOUR_MINUTE_SECOND)
//    private Double[] sampleTime;

    @Schema(description = "捕获样本数")
    private Integer samplesPerCapture; // 新增字段

    @Schema(description = "传输介质")
    private String medium;

    @Schema(description = "采样率(Hz)")
    private Double sampleRate;

    @Schema(description = "中心频率(Hz)")
    private Double centerFrequency;

    @Schema(description = "带宽(Hz)")
    private Double bandwidth;

    @Schema(description = "信号是否注入")
    private String signalInject;//修改

    @Schema(description = "参考电平")
    private Double referenceLevel;

    @Schema(description = "比例因子")
    private Double scaleFactor;

    @Schema(description = "信号类型")
    private String signalType;

    @Schema(description = "信号特殊类型")
    private String signalSpecialType;

    @Schema(description = "创建时间")
    @DateTimeFormat(pattern = FORMAT_YEAR_MONTH_DAY_HOUR_MINUTE_SECOND)
    private LocalDateTime[] createTime;

}