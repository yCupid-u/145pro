# electric_iq_sample表新增signal_special_type字段修改说明

## 修改概述
为electric_iq_sample表添加了signal_special_type字段，用于存储信号的特殊类型信息。该字段可以通过相关接口进行设置和查询。

## 修改文件列表

### 1. 数据库实体类 (DO)
- **文件**: `IqSampleDO.java`
- **修改内容**: 添加了`signalSpecialType`字段，用于映射数据库中的`signal_special_type`列

### 2. 请求VO类
- **文件**: `IqSampleSaveReqVO.java`
- **修改内容**: 添加了`signalSpecialType`字段，支持创建和更新操作时传入信号特殊类型
- **文件**: `IqSamplePageReqVO.java`
- **修改内容**: 添加了`signalSpecialType`字段，支持分页查询时按信号特殊类型过滤
- **文件**: `CaptureTaskCreateReqVO.java`
- **修改内容**: 添加了`signalSpecialType`字段，支持在采集任务创建时指定信号特殊类型

### 3. 响应VO类
- **文件**: `IqSampleRespVO.java`
- **修改内容**: 添加了`signalSpecialType`字段，支持在响应中返回信号特殊类型信息

### 4. 数据访问层
- **文件**: `IqSampleMapper.java`
- **修改内容**: 在分页查询条件中添加了`signalSpecialType`的条件查询支持

### 5. 业务逻辑层
- **文件**: `IqSampleServiceImpl.java`
- **修改内容**: 在`createIqSamplesFromSlices`方法中添加了`signalSpecialType`字段的设置

### 6. 数据库迁移脚本
- **文件**: `update_electric_iq_sample_signal_special_type.sql`
- **修改内容**: 新增signal_special_type列的SQL脚本

## 接口功能

### 数据采集接口 (/electric/capture/start)
- 现在支持在创建采集任务时传入`signal_special_type`参数
- 采集完成后，会自动将该字段值保存到数据库中

### IQ样本管理接口
- **创建**: POST /electric/iq-sample/create 支持传入`signalSpecialType`
- **更新**: PUT /electric/iq-sample/update 支持更新`signalSpecialType`
- **查询**: GET /electric/iq-sample/get 返回包含`signalSpecialType`的信息
- **分页查询**: GET /electric/iq-sample/page 支持按`signalSpecialType`过滤
- **导出**: GET /electric/iq-sample/export-excel 导出时包含`signalSpecialType`信息

## 使用示例

### 1. 创建采集任务时指定信号特殊类型
```json
{
    "center_freq": 10000000,
    "sample_rate": 50000000,
    "bandwidth": 5000000,
    "duration_s": 10,
    "reference_level": -25,
    "filename": "test_capture",
    "medium": "net",
    "signal_type": "数据报文信号",
    "signal_special_type": "特殊加密信号"
}
```

### 2. 分页查询时按信号特殊类型过滤
```
GET /electric/iq-sample/page?signalSpecialType=特殊加密信号&pageNo=1&pageSize=10
```

## 注意事项
1. signal_special_type字段为可选字段，可以为空
2. 在采集任务中，如果不指定signal_special_type，则该字段值为null
3. 已执行数据库迁移脚本添加新列后，需要重启应用以确保字段映射生效
4. 该字段支持中文和英文，建议统一命名规范

## 验证方法
1. 执行数据库迁移脚本
2. 重启应用
3. 使用采集接口创建包含signal_special_type的任务
4. 查询IQ样本列表，验证字段是否正确保存和返回
