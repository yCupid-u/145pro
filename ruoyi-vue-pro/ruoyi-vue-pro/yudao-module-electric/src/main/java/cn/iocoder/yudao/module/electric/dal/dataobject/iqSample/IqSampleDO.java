package cn.iocoder.yudao.module.electric.dal.dataobject.iqSample;

import lombok.*;
import java.util.*;
import java.time.LocalDateTime;
import java.time.LocalDateTime;
import com.baomidou.mybatisplus.annotation.*;
import cn.iocoder.yudao.framework.mybatis.core.dataobject.BaseDO;

/**
 * IQ样本 DO
 *
 * @author 芋道源码
 */
@TableName("electric_iq_sample")
@KeySequence("electric_iq_sample_seq") // 用于 Oracle、PostgreSQL、Kingbase、DB2、H2 数据库的主键自增。如果是 MySQL 等数据库，可不写。
@Data
@EqualsAndHashCode(callSuper = true)
@ToString(callSuper = true)
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class IqSampleDO extends BaseDO {

    /**
     * IQ样本ID
     */
    @TableId
    private Long id;

    /**
     * 文件大小 (字节)
     */
    private Long fileSize;
    /**
     * 文件存储路径
     */
    private String path;
    /**
     * 文件名
     */
    private String fileName;
//    /**
//     * 信号类型
//     */
//    private String signalType;
    /**
     * 样本状态
     */
    private Integer status;
//    /**
//     * 采样时间(秒)
//     */
//    private Double sampleTime;

    /**
     * 传输介质
     */
    private String medium;
    /**
     * 采样率(Hz)
     */
    // 【修正点 1】新增 sampleRate 字段
    private Double sampleRate;
    /**
     * 中心频率(Hz)
     */
    private Double centerFrequency;
    /**
     * 带宽(Hz)
     */
    private Double bandwidth;
    /**
     * 信号注入判断
     */
    private String signalInject;  //替换成是否注入
    /**
     * 参考电平
     */
    private Double referenceLevel;

    /**
     * 抽取 (Decimation)
     */
    private Integer decimation;
    /**
     * 捕获样本数 (每次捕获的样本数)
     */
    private Integer samplesPerCapture; // 新增字段

    /**
     * 比例因子 (IQ 校正因子)
     */
    // 【修正点 2】将 scaleFactor 的类型从 String 改为 Double
    private Double scaleFactor;

    /**
     * 信号类型
     */
    private String signalType;

    /**
     * 信号特殊类型
     */
    private String signalSpecialType;

}