联系方式：support@signalhound.com

先决条件：
使用Python接口函数需要Python 3。
API已经在Windows上用Python 3.6.1测试。

在使用Python之前，必须完全安装Spike软件界面功能。此外，确保SM接收器稳定，在使用Python接口之前，先在Spike中运行。

使用Python接口需要几个SciPy和NumPy包
由于需要快速阵列处理。最简单的方法是安装SciPy堆栈，可在此处获得：https://www.scipy.org/install.html.
或者，可以安装必要的单独软件包。

在我们的测试中，我们使用了适用于Windows的64位版本的Anaconda。

目的：
该项目使用户能够检索采样的智商数据和频率
从SM接收机通过许多便利功能进行扫描
用Python编写。这些函数作为对我们的SM API的绑定，
并执行通信所需的大部分C共享库接口与接收器。

设置：

#窗户
将sm_api.py和sm_api.dll文件放入smdevice/文件夹中。

要从smdevice/目录外部调用函数，您可能需要添加
smdevice文件夹到Python搜索路径和系统路径。这是可以做到的
通过在以下位置编辑PATH和PYTHONPATH：控制面板>系统和安全>系统>高级系统设置>高级>环境变量>系统变量。

#Linux
将sm_api.py和sm_api.so文件放入smdevice/文件夹中。

编辑sm_api.py中的行

smlib=CDLL（“smdevice/sm_api.dll”）
向
smlib=CDLL（“smdevice/sm_api.so”）。

---

要运行示例脚本，请导航到包含示例的文件夹
.py文件。每个示例文件都是独立的，并提供了调用
为SM200/435提供了Python函数。

用途：
“Public”标题下的函数可以从外部脚本调用。
除了内存管理之外，它们在功能上与C对应物等效
由API而不是用户处理。数据由Numpy数组返回
采集功能。
