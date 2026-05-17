# 日志格式化输出
import logging
import os
import sys
import math
import json
# from signal_plot import time_plot
import numpy as np
import pandas as pd
# # import torch
# # import torch.nn as nn
# import tensorflow as tf
from tqdm import tqdm
# import torch.nn.functional as F
# from tensorflow.keras import backend

def detect_feature(data):
    s = pd.Series(data)
    # 1、均值
    df_mean = data.mean()
    # 2、方差
    df_var = data.var()
    # 3、偏度
    df_skew = s.skew()
    # 4、峭度
    df_kurt = s.kurt()
    # 5、标准差
    df_std = data.std()
    # # 6、均方根
    df_rms = np.sqrt(pow(df_mean, 2) + pow(df_std, 2))
    # # 7、方根幅值
    df_RMSA = ((np.sqrt(abs(data))).mean()) ** 2
    # 8、整流平均值（绝对平均值）
    df_arv = (abs(data)).mean()
    # 9、峰峰值
    df_VPP = max(data) - min(data)
    # 10、波形因子
    df_Formfactor = df_rms / ((abs(data)).mean())
    # 11、峰值因子
    df_Peakfactor = (max(data)) / df_rms
    # 12、裕度因子
    df_Clearancefactor = df_VPP / (df_RMSA)
    # 13、脉冲因子
    df_Impulsefactor = (max(data)) / df_arv
    feature_list = [df_var, df_std, df_VPP, df_Formfactor, df_Peakfactor, df_Clearancefactor, df_Impulsefactor]
    return feature_list

def detect_carrier_iq(data, win_size):
    win_num = len(data) // win_size
    feature_list = []
    for i in range(win_num):
        win_data = data[i * win_size: (i + 1) * win_size]
        feature_list.append(detect_feature(win_data))
    feature_list = np.array(feature_list)
    # for i in range(len(feature_list[0])):
    #     time_plot(feature_list[:,i])
    result = []
    for col in range(feature_list.shape[1]):
        col_max = (np.max(feature_list[:, col]) + np.min(feature_list[:, col])) / 2  # 计算每列均值
        count = np.sum(feature_list[:, col] > col_max)
        # print(count)
        if count > (len(feature_list) // 3):
            result.append(False)
        else:
            result.append(True)
    count_true = np.count_nonzero(result)
    count_false = len(result) - count_true
    final_result = True if count_true > count_false else False
    return final_result


def scale_to_new_range(data, new_min, new_max):
    data = np.array(data, dtype="float32")
    old_min = np.min(data)
    old_max = np.max(data)
    a = (new_max - new_min) / (old_max - old_min)
    b = new_min - a*old_min
    new_data = a*data+b
    return new_data

def get_logger(log_name):
    LOG_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"
    DATE_FORMAT = "%m/%d/%Y %H:%M:%S %p"  # 日期格式
    fp = logging.FileHandler('./{}.log'.format(log_name), encoding='utf-8')
    fs = logging.StreamHandler()
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT, datefmt=DATE_FORMAT, handlers=[fp, fs])  # 调用
    logger = logging.getLogger(__name__)
    return logger


def mkdir_recursively(path):
    """
    Create the path recursively, same as os.makedirs().

    Return True if success, or return False.

    e.g.
    mkdir_recursively('d:\\a\\b\\c') will create the d:\\a, d:\\a\\b, and d:\\a\\b\\c if these paths does not exist.
    """

    # First transform '\\' to '/'
    local_path = path.replace('\\', '/')
    log = get_logger('mg-cnn')

    path_list = local_path.split('/')
    print
    path_list

    if path_list is None: return False

    # For windows, we should add the '\\' at the end of disk name. e.g. C: -> C:\\
    disk_name = path_list[0]
    if disk_name[-1] == ':': path_list[0] = path_list[0] + '\\'

    dir = ''
    for path_item in path_list:
        dir = os.path.join(dir, path_item)
        print
        "dir:", dir
        if os.path.exists(dir):
            if os.path.isdir(dir):
                log.debug("mkdir skipped: {}, already exist.".format(dir))
            else:  # Maybe a regular file, symlink, etc.
                log.debug("Invalid directory already exist: {}".format(dir))
                return False
        else:
            try:
                os.mkdir(dir)
            except Exception as e:
                log.error("mkdir error: {}".format(dir))
                return False
    return True


# def h5_to_pb(h5_model, output_dir, model_name, out_prefix="output_", log_tensorboard=True):
#     """.h5模型文件转换成pb模型文件
#     Argument:
#         h5_model: str
#             .h5模型文件
#         output_dir: str
#             pb模型文件保存路径
#         model_name: str
#             pb模型文件名称
#         out_prefix: str
#             根据训练，需要修改
#         log_tensorboard: bool
#             是否生成日志文件
#     Return:
#         pb模型文件
#     """
#     mkdir_recursively(output_dir)
#     out_nodes = []
#     for i in range(len(h5_model.outputs)):
#         name = out_prefix + str(i + 1)
#         # log.info('input_name:{}'.format(name))
#         out_nodes.append(name)
#         tf.identity(h5_model.output[i], name)
#     sess = backend.get_session()
#
#     from tensorflow.python.framework import graph_util, graph_io
#     # 写入pb模型文件
#     init_graph = sess.graph.as_graph_def()
#     main_graph = graph_util.convert_variables_to_constants(sess, init_graph, out_nodes)
#     graph_io.write_graph(main_graph, output_dir, name=model_name, as_text=False)
#     # 输出日志文件
#     if log_tensorboard:
#         from tensorflow.python.tools import import_pb_to_tensorboard
#         import_pb_to_tensorboard.import_to_tensorboard(os.path.join(output_dir, model_name), output_dir)


# using by vision transformer
def forward_hook(self, input, output):
    if type(input[0]) in (list, tuple):
        self.X = []
        for i in input[0]:
            x = i.detach()
            x.requires_grad = True
            self.X.append(x)
    else:
        self.X = input[0].detach()
        self.X.requires_grad = True

    self.Y = output

# class RelProp(nn.Module):
#     def __init__(self):
#         super(RelProp, self).__init__()
#         # if not self.training:
#         self.register_forward_hook(forward_hook)
#
#     def gradprop(self, Z, X, S):
#         C = torch.autograd.grad(Z, X, S, retain_graph=True)
#         return C
#
#     def relprop(self, R, alpha):
#         return R
#
# def safe_divide(a, b):
#     den = b.clamp(min=1e-9) + b.clamp(max=1e-9)
#     den = den + den.eq(0).type(den.type()) * 1e-9
#     return a / den * b.ne(0).type(b.type())
#
# class Conv1d(nn.Conv1d, RelProp):
#     def gradprop2(self, DY, weight):
#         Z = self.forward(self.X)
#
#         output_padding = self.X.size()[2] - (
#                 (Z.size()[2] - 1) * self.stride[0] - 2 * self.padding[0] + self.kernel_size[0])
#
#         return F.conv_transpose2d(DY, weight, stride=self.stride, padding=self.padding, output_padding=output_padding)
#
#     def relprop(self, R, alpha):
#         if self.X.shape[1] == 3:
#             pw = torch.clamp(self.weight, min=0)
#             nw = torch.clamp(self.weight, max=0)
#             X = self.X
#             L = self.X * 0 + \
#                 torch.min(torch.min(torch.min(self.X, dim=1, keepdim=True)[0], dim=2, keepdim=True)[0], dim=3,
#                           keepdim=True)[0]
#             H = self.X * 0 + \
#                 torch.max(torch.max(torch.max(self.X, dim=1, keepdim=True)[0], dim=2, keepdim=True)[0], dim=3,
#                           keepdim=True)[0]
#             Za = torch.conv1d(X, self.weight, bias=None, stride=self.stride, padding=self.padding) - \
#                  torch.conv1d(L, pw, bias=None, stride=self.stride, padding=self.padding) - \
#                  torch.conv1d(H, nw, bias=None, stride=self.stride, padding=self.padding) + 1e-9
#
#             S = R / Za
#             C = X * self.gradprop2(S, self.weight) - L * self.gradprop2(S, pw) - H * self.gradprop2(S, nw)
#             R = C
#         else:
#             beta = alpha - 1
#             pw = torch.clamp(self.weight, min=0)
#             nw = torch.clamp(self.weight, max=0)
#             px = torch.clamp(self.X, min=0)
#             nx = torch.clamp(self.X, max=0)
#
#             def f(w1, w2, x1, x2):
#                 Z1 = F.conv1d(x1, w1, bias=None, stride=self.stride, padding=self.padding)
#                 Z2 = F.conv1d(x2, w2, bias=None, stride=self.stride, padding=self.padding)
#                 S1 = safe_divide(R, Z1)
#                 S2 = safe_divide(R, Z2)
#                 C1 = x1 * self.gradprop(Z1, x1, S1)[0]
#                 C2 = x2 * self.gradprop(Z2, x2, S2)[0]
#                 return C1 + C2
#
#             activator_relevances = f(pw, nw, px, nx)
#             inhibitor_relevances = f(nw, pw, px, nx)
#
#             R = alpha * activator_relevances - beta * inhibitor_relevances
#         return R



if __name__ == '__main__':
    # model = load_model('./training/12DB-model/12DB.h5')
    # h5_to_pb(model, output_dir='./training/12DB-model', model_name='12DB.pb')
    pass
