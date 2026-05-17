// ===================================================================================
// =============================  POM.xml Dependencies ===============================
// ===================================================================================
// 请在您的主 pom.xml 或对应模块的 pom.xml 中，确保有以下依赖：
/*

*/

//
//
//// ########## MODULE: iq (或您项目中的 electric 模块) ##########
//// 该模块下的 VO, DO, Mapper, Controller 均使用您已有的代码。
//// 这里只展示被 feature 模块依赖的 Service 层接口和实现。
//
//// 文件路径: .../service/iqSample/IqSampleService.java
//package cn.iocoder.yudao.module.electric.service.iqSample;
//
//import cn.iocoder.yudao.module.electric.dal.dataobject.iqSample.IqSampleDO;
//import java.util.List;
//
///**
// * IQ样本 Service 接口
// * (此接口为您已有的 IqSampleService，仅展示被依赖的部分)
// */
//public interface IqSampleService {
//    /**
//     * 获得IQ样本列表
//     * @return IQ样本列表
//     */
//    List<IqSampleDO> getSampleList(); // 假设您有此方法或类似的分页方法
//
//    /**
//     * 获得指定IQ样本
//     * @param id 样本编号
//     * @return IQ样本
//     */
//    IqSampleDO getSample(Long id);
//}
//
//// 文件路径: .../service/iqSample/IqSampleServiceImpl.java
//package cn.iocoder.yudao.module.electric.service.iqSample;
//
//import cn.iocoder.yudao.framework.common.exception.util.ServiceExceptionUtil;
//import cn.iocoder.yudao.module.electric.dal.dataobject.iqSample.IqSampleDO;
//import cn.iocoder.yudao.module.electric.dal.mysql.iqSample.IqSampleMapper;
//import org.springframework.stereotype.Service;
//import javax.annotation.Resource;
//import java.util.List;
//// 假设您的错误码常量在 electric 模块下
//// import static cn.iocoder.yudao.module.electric.enums.ErrorCodeConstants.SAMPLE_NOT_EXISTS;
//
//@Service
//public class IqSampleServiceImpl implements IqSampleService {
//    @Resource
//    private IqSampleMapper sampleMapper;
//
//    @Override
//    public List<IqSampleDO> getSampleList() {
//        return sampleMapper.selectList();
//    }
//
//    @Override
//    public IqSampleDO getSample(Long id) {
//        IqSampleDO sample = sampleMapper.selectById(id);
//        if (sample == null) {
//            // 请确保您有对应的错误码定义
//            // throw ServiceExceptionUtil.exception(SAMPLE_NOT_EXISTS);
//            throw new RuntimeException("IQ样本不存在");
//        }
//        return sample;
//    }
//}


// ########## MODULE: feature (这是您需要新增的模块) ##########





