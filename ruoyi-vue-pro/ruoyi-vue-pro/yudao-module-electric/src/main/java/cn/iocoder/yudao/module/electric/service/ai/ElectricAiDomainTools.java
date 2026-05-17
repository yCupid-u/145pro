package cn.iocoder.yudao.module.electric.service.ai;

import cn.iocoder.yudao.framework.common.pojo.CommonResult;
import cn.iocoder.yudao.module.electric.controller.admin.feature.vo.FeatureRespVO;
import cn.iocoder.yudao.module.electric.controller.admin.kg.KgController;
import cn.iocoder.yudao.module.electric.dal.dataobject.iqSample.IqSampleDO;
import cn.iocoder.yudao.module.electric.service.feature.FeatureService;
import cn.iocoder.yudao.module.electric.service.iqSample.IqSampleService;
import dev.langchain4j.agent.tool.P;
import dev.langchain4j.agent.tool.Tool;
import jakarta.annotation.Resource;
import org.springframework.stereotype.Component;

import java.util.List;

@Component
public class ElectricAiDomainTools {

    @Resource
    private IqSampleService iqSampleService;

    @Resource
    private FeatureService featureService;

    @Resource
    private KgController kgController;

    @Tool("获取单个 IQ 样本的基础业务画像")
    public String getSampleProfile(@P("样本编号") Long sampleId) {
        IqSampleDO sample = iqSampleService.getIqSample(sampleId);
        if (sample == null) {
            return "样本不存在: " + sampleId;
        }
        return "sampleId=" + sample.getId()
                + ", fileName=" + sample.getFileName()
                + ", medium=" + sample.getMedium()
                + ", signalType=" + sample.getSignalType()
                + ", signalSpecialType=" + sample.getSignalSpecialType()
                + ", signalInject=" + sample.getSignalInject()
                + ", sampleRate=" + sample.getSampleRate()
                + ", centerFrequency=" + sample.getCenterFrequency()
                + ", bandwidth=" + sample.getBandwidth()
                + ", referenceLevel=" + sample.getReferenceLevel()
                + ", path=" + sample.getPath();
    }

    @Tool("计算指定样本的关键特征")
    public String calculateKeyFeatures(@P("样本编号") Long sampleId) {
        FeatureRespVO respVO = featureService.calculateKeyFeaturesForSample(sampleId);
        return respVO == null ? "关键特征计算失败" : String.valueOf(respVO.getFeatures());
    }

    @Tool("列出知识图谱可用的泄漏源列表")
    public String listKnowledgeGraphSources() {
        CommonResult<List<String>> result = kgController.getLeakageSources();
        return result.getCode() == 0 ? String.valueOf(result.getData()) : result.getMsg();
    }

    @Tool("调用现有知识图谱文本分析能力")
    public String analyzeKnowledgeGraphText(@P("待分析的源名称或实体名称") String sourceName) {
        KgController.KgRequestVO reqVO = new KgController.KgRequestVO();
        reqVO.setSource_name(sourceName);
        CommonResult<String> result = kgController.textAnalyze(reqVO);
        return result.getCode() == 0 ? result.getData() : result.getMsg();
    }
}
