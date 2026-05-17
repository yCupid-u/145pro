from neo4j import GraphDatabase
import csv

def format_number(num):
    if num < 1000:
        return f"{num}"  # 不需要转换
    elif num < 1000000:
        return f"{num / 1000}k"  # 转换为千
    elif num < 1000000000:
        return f"{num / 1000000}M"
    return None

class Neo4jConnector:
    def __init__(self, url, user_name, password):
        self.driver = GraphDatabase.driver(url, auth=(user_name, password))
        self.dict_set = None
        self.load_dict()

    def load_dict(self):
        # 读取 dict.txt 文件，将其内容保存到一个集合中
        self.dict_set = set()
        with open("resources/dict.txt", "r", encoding="utf-8") as f:
            for line in f:
                self.dict_set.add(line.strip())


    '''查询实体并返回节点'''
    def get_entities(self, cql):
        result = self.driver.run(cql)

        # 处理查询结果
        entities = []
        for record in result:
            # record 中包含查询结果的信息
            node = record.get('s')
            entities.append({"编号": node["编号"], "名称": node['名称'], "补充说明": node["补充说明"]})# 获取节点
            # entity_properties = dict(node)  # 将节点属性转换为字典
            # entities.append({'node_id': node.identity, 'properties': entity_properties})

        return entities

    '''使用cypher语句进行查询'''

    def sql_query(self, cql):
        with self.driver.session() as session:
            result = session.run(cql)
            data = [record.data() for record in result]
            return data if data else '查询失败'

    def clear_all_data(self):
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")

    def KGAnalyze(self, source_name):
        cql = "MATCH (n:`泄漏源`)-[r:`泄漏方式`]->(s) where n.`名称`='" + source_name + "' RETURN s.`名称` as name"
        leakage_way = self.sql_query(cql)
        if leakage_way == "查询失败":
            return ""
        if leakage_way != "查询失败":
            leakage_way = leakage_way[0]
            output_model = "信号疑似从" + source_name + "泄漏。"
            output_model += '信号通过' + leakage_way['name'] + '产生，'
        cql = "MATCH (n:`泄漏源`)-[r:`属于`]->(s:`信号类型`) where n.`名称`='" + source_name + "' RETURN s.`名称` as name"
        temp_str = self.sql_query(cql)
        if temp_str != "查询失败":
            temp_str = temp_str[0]
            output_model += '属于' + temp_str['name'] + '。\n'

        cql = "MATCH (n:`泄漏源`)-[r:`方案`]->(s) where n.`名称`='" + source_name + "' RETURN s.`名称` as name"
        temp_str = self.sql_query(cql)
        output1 = ''
        output2 = ''
        output3 = ''
        if temp_str != "查询失败":
            for t in temp_str:
                if '非结构化' in t['name']:
                    continue
                if '识别测试' in t['name']:
                    output1 = "\n通过图谱推荐，建议使用"
                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`检测设备`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`名称` as name"
                    temp_node = self.sql_query(cql)
                    device = ''
                    for tt in temp_node:
                        output1 += tt['name'] + '、'
                        device += tt['name'] + '、'
                    l = len(output1)
                    output1 = output1[:l - 1] + "采集泄漏源的信号，可以使用如下参数进行信号采集：\n"

                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`采样率`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`数值` as name"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output1 += "    * 最低采样率：" + format_number(float(canshu['name'])) + "/s\n"
                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`带宽`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`起始频率` as start, s.`终止频率` as end"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output1 += "    * 采样带宽：" + format_number(float(canshu['start'])) + 'Hz~' + format_number(
                        float(canshu['end'])) + "Hz\n"
                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`参考电平`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`数值` as name"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output1 += "    * 参考电平：" + canshu['name'] + "dBm\n"
                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`采样时长`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`数值` as name"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output1 += "    * 采样时长：" + canshu['name'] + "s\n"

                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`泄漏源`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`名称` as name"
                    canshu = self.sql_query(cql)
                    output1 += "    所用到的陪试设备包括："
                    for tt in canshu:
                        output1 += tt['name'] + '、'
                    l = len(output1)
                    output1 = output1[:l - 1]
                    output1 += "\n"

                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`算法`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`名称` as name, s.`介绍` as info"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output1 += "    建议使用" + canshu['name'] + "对" + device[:len(device) - 1] + "采集到的信号进行处理。\n"

                if '特征提取' in t['name']:
                    output2 = "\n通过图谱推荐，建议使用"
                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`检测设备`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`名称` as name"
                    temp_node = self.sql_query(cql)
                    device = ''
                    for tt in temp_node:
                        output2 += tt['name'] + '、'
                        device += tt['name'] + '、'
                    l = len(output2)
                    output2 = output2[:l - 1] + "采集泄漏源的信号，可以使用如下参数进行信号采集：\n"

                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`采样率`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`数值` as name"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output2 += "    * 最低采样率：" + format_number(float(canshu['name'])) + "/s\n"
                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`采样时长`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`数值` as name"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output2 += "    * 采样时长：" + canshu['name'] + "s\n"

                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`泄漏源`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`名称` as name"
                    canshu = self.sql_query(cql)
                    output2 += "    所用到的陪试设备包括："
                    for tt in canshu:
                        output2 += tt['name'] + '、'
                    l = len(output2)
                    output2 = output2[:l - 1]
                    output2 += "\n"

                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`算法`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`名称` as name, s.`介绍` as info"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output2 += "    建议使用" + canshu['name'] + "对" + device[:len(device) - 1] + "采集到的信号进行处理。\n"

        if output1 == '':
            cql = "MATCH (n:`检测设备`)-[r:`采集`]->(s:`泄漏途径`) where s.`名称`='" + leakage_way[
                'name'] + "' RETURN s.`介绍` as info, n.`名称` as name, n.`介绍` as info2"
            add_output1 = self.sql_query(cql)
            if add_output1 != "查询失败":
                add_output1 = add_output1[0]
                output3 += add_output1['info'] + '建议使用' + add_output1['name'] + '采集泄漏的电磁信号，' + add_output1[
                    'info2']

        return (output_model + output1 + output2 + output3)

    def KGAnalyze2(self, source_name):
        cql = "MATCH (n:`泄漏源`)-[r:`泄漏方式`]->(s) where n.`名称`='" + source_name + "' RETURN s.`名称` as name"
        leakage_way = self.sql_query(cql)
        if leakage_way == "查询失败":
            return ""
        if leakage_way != "查询失败":
            leakage_way = leakage_way[0]
            output_model = source_name + "上会发送电磁泄漏。"
            output_model += '信号通过' + leakage_way['name'] + '产生，'
        cql = "MATCH (n:`泄漏源`)-[r:`属于`]->(s:`信号类型`) where n.`名称`='" + source_name + "' RETURN s.`名称` as name"
        temp_str = self.sql_query(cql)
        if temp_str != "查询失败":
            temp_str = temp_str[0]
            output_model += '属于' + temp_str['name'] + '。\n'

        cql = "MATCH (n:`泄漏源`)-[r:`方案`]->(s) where n.`名称`='" + source_name + "' RETURN s.`名称` as name"
        temp_str = self.sql_query(cql)
        output1 = ''
        output2 = ''
        output3 = ''
        if temp_str != "查询失败":
            for t in temp_str:
                if '非结构化' in t['name']:
                    continue
                if '识别测试' in t['name']:
                    output1 = "\n通过图谱推荐，建议使用"
                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`检测设备`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`名称` as name"
                    temp_node = self.sql_query(cql)
                    device = ''
                    for tt in temp_node:
                        output1 += tt['name'] + '、'
                        device += tt['name'] + '、'
                    l = len(output1)
                    output1 = output1[:l - 1] + "采集泄漏源的信号，可以使用如下参数进行信号采集：\n"

                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`采样率`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`数值` as name"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output1 += "    * 最低采样率：" + format_number(float(canshu['name'])) + "/s\n"
                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`带宽`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`起始频率` as start, s.`终止频率` as end"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output1 += "    * 采样带宽：" + format_number(float(canshu['start'])) + 'Hz~' + format_number(
                        float(canshu['end'])) + "Hz\n"
                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`参考电平`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`数值` as name"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output1 += "    * 参考电平：" + canshu['name'] + "dBm\n"
                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`采样时长`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`数值` as name"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output1 += "    * 采样时长：" + canshu['name'] + "s\n"

                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`泄漏源`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`名称` as name"
                    canshu = self.sql_query(cql)
                    output1 += "    所用到的陪试设备包括："
                    for tt in canshu:
                        output1 += tt['name'] + '、'
                    l = len(output1)
                    output1 = output1[:l - 1]
                    output1 += "\n"

                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`算法`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`名称` as name, s.`介绍` as info"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output1 += "    建议使用" + canshu['name'] + "对" + device[:len(device) - 1] + "采集到的信号进行处理。\n"

                if '特征提取' in t['name']:
                    output2 = "\n通过图谱推荐，建议使用"
                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`检测设备`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`名称` as name"
                    temp_node = self.sql_query(cql)
                    device = ''
                    for tt in temp_node:
                        output2 += tt['name'] + '、'
                        device += tt['name'] + '、'
                    l = len(output2)
                    output2 = output2[:l - 1] + "采集泄漏源的信号，可以使用如下参数进行信号采集：\n"

                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`采样率`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`数值` as name"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output2 += "    * 最低采样率：" + format_number(float(canshu['name'])) + "/s\n"
                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`采样时长`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`数值` as name"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output2 += "    * 采样时长：" + canshu['name'] + "s\n"

                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`泄漏源`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`名称` as name"
                    canshu = self.sql_query(cql)
                    output2 += "    所用到的陪试设备包括："
                    for tt in canshu:
                        output2 += tt['name'] + '、'
                    l = len(output2)
                    output2 = output2[:l - 1]
                    output2 += "\n"

                    cql = "MATCH (n:`检测方案`)-[r:`使用`]->(s:`算法`) where n.`名称`='" + t[
                        'name'] + "' RETURN s.`名称` as name, s.`介绍` as info"
                    canshu = self.sql_query(cql)
                    canshu = canshu[0]
                    output2 += "    建议使用" + canshu['name'] + "对" + device[:len(device) - 1] + "采集到的信号进行处理。\n"

        if output1 == '':
            cql = "MATCH (n:`检测设备`)-[r:`采集`]->(s:`泄漏途径`) where s.`名称`='" + leakage_way[
                'name'] + "' RETURN s.`介绍` as info, n.`名称` as name, n.`介绍` as info2"
            add_output1 = self.sql_query(cql)
            if add_output1 != "查询失败":
                add_output1 = add_output1[0]
                output3 += add_output1['info'] + '建议使用' + add_output1['name'] + '采集泄漏的电磁信号，' + add_output1[
                    'info2']

        return (output_model + output1 + output2 + output3)

    def find_explain(self, name):
        # 泄漏源的相关信息
        output3 = "\n通过图谱推理，" + name + "的相关信息如下：\n"
        cql = "MATCH (n) WHERE n.名称 = '" + name + "' RETURN n.介绍 AS r1, n.功能介绍 AS r2, n.泄漏机理 AS r3, n.使用方式 AS r4"
        # cql = "match (n:`泄漏源`) where n.`名称`='" + source_name + "' return n.功能介绍 as r1, n.泄漏机理 as r2, n.防护措施 as r3"
        temp_str = self.sql_query(cql)
        temp_str = temp_str[0]
        if temp_str != "查询失败":
            if temp_str['r1']:
                output3 += "    *" + temp_str['r1'] + '\n'
            if temp_str['r2']:
                output3 += "    *" + temp_str['r2'] + '\n'
            if temp_str['r3']:
                output3 += "    *" + temp_str['r3'] + '\n'
            if temp_str['r4']:
                output3 += "    *" + temp_str['r4'] + '\n'
        return output3

    '''(新功能) 获取所有泄漏源的名称'''

    def get_all_leakage_sources(self):
        cql = "MATCH (n:`泄漏源`) RETURN n.`名称` as name"
        results = self.sql_query(cql)
        if results == "查询失败" or not results:
            return []
        return sorted([record['name'] for record in results])

if __name__ == '__main__':
    source_name = '电源线'
    driver = Neo4jConnector("bolt://localhost:7687", "neo4j", "123456")
    print(driver.KGAnalyze(source_name))
    print(driver.KGAnalyze2("网线和电源线是泄漏源吗？"))
# if __name__ == '__main__':
#     # 1. 替换为你的数据库连接信息
#     driver = Neo4jConnector("bolt://localhost:7687", "neo4j", "123456")
#
#     # 2. 定义一个查询语句来获取所有泄漏源的名称
#     query_for_names = "MATCH (n:泄漏源) RETURN n.名称 AS name"
#
#     # 3. 调用函数并打印结果
#     leakage_sources = driver.sql_query(query_for_names)
#     print("数据库中可用的泄漏源名称有:")
#     for source in leakage_sources:
#         print(source['name'])