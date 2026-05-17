"""
    加载一维或者二维的数据
"""
import os
import numpy as np
from utils import get_logger


class LoadData(object):

    def __init__(self, data_path, shape=(16384, 1),  logger=None):
        self.data_path = data_path
        self.feature_length = shape[0]
        self.channel = shape[1]
        self.dataset_x = None
        self.dataset_labels = None
        self.train_x = None
        self.train_y = None
        self.test_x = None
        self.test_y = None
        self.class_dirs = os.listdir(self.data_path)
        self.n_classes = 0
        self.logger = None
        for class_dir in self.class_dirs:
            sub_dir_path = os.path.join(self.data_path, class_dir)
            if os.path.isdir(sub_dir_path) and class_dir.isdigit():
                self.n_classes += 1
        if logger is None:
            self.logger = get_logger('load_data')
        else:
            self.logger = logger
        pass

    def init_data(self):
        self.train_x = np.empty(shape=[0, self.feature_length, self.channel])
        self.train_y = np.empty(shape=[0], dtype=int)
        self.test_x = np.empty(shape=[0, self.feature_length, self.channel])
        self.test_y = np.empty(shape=[0], dtype=int)
        pass

    def reshape(self, file_path, class_label):
        sample_x = np.fromfile(file_path, 'float32')
        # sample_x = np.load(file_path)
        sample_x = np.reshape(sample_x, (1, self.feature_length, self.channel))
        # sample_x = np.reshape(sample_x, (len(sample_x), self.feature_length, self.channel))
        sample_y = np.full(len(sample_x), class_label)
        return sample_x, sample_y

    @staticmethod
    def permutation(dataset, labels):
        permutation = np.random.permutation(labels.shape[0])
        shuffled_dataset = dataset[permutation, :, :]
        shuffled_labels = labels[permutation]
        return shuffled_dataset, shuffled_labels

    def split_data_by_file_num(self, k, n):
        self.init_data()
        for class_dir in self.class_dirs:
            sub_dir_path = os.path.join(self.data_path, class_dir)
            if os.path.isdir(sub_dir_path) and class_dir.isdigit():
                class_index = int(class_dir)
                files = sorted(os.listdir(sub_dir_path))
                length = len(files)
                each = length // k
                if n - 1 >= 0:
                    for file_name in files[:n * each]:
                        sample_x, sample_y = self.reshape(os.path.join(sub_dir_path, file_name), class_index)
                        self.train_x = np.concatenate((self.train_x, sample_x), axis=0)
                        self.train_y = np.concatenate((self.train_y, sample_y), axis=0)
                        # self.logger.info("{}-is train data".format(file_name))
                if n + 1 < k:
                    for file_name in files[(n + 1) * each:]:
                        sample_x, sample_y = self.reshape(os.path.join(sub_dir_path, file_name), class_index)
                        self.train_x = np.concatenate((self.train_x, sample_x), axis=0)
                        self.train_y = np.concatenate((self.train_y, sample_y), axis=0)
                        # self.logger.info("{}-is train data".format(file_name))
                for file_name in files[n * each: (n + 1) * each]:
                    sample_x, sample_y = self.reshape(os.path.join(sub_dir_path, file_name), class_index)
                    self.test_x = np.concatenate((self.test_x, sample_x), axis=0)
                    self.test_y = np.concatenate((self.test_y, sample_y), axis=0)
                    # self.logger.info("{}-is test data".format(file_name))
        self.train_x, self.train_y = self.permutation(self.train_x, self.train_y)
        self.test_x, self.test_y = self.permutation(self.test_x, self.test_y)
        self.logger.info('train data - {}'.format(len(self.train_x)))
        self.logger.info('test data - {}'.format(len(self.test_x)))
        pass

    def split_data_by_sample_num(self, k, n):
        self.init_data()
        if self.dataset_x is None and self.dataset_labels is None:
            self.load_data_by_path(self.data_path)
        data = self.dataset_x
        labels = self.dataset_labels
        length = len(data)
        each = length // k
        if n - 1 >= 0:
            self.train_x = np.concatenate((self.train_x, data[:n * each]), axis=0)
            self.train_y = np.concatenate((self.train_y, labels[:n * each]), axis=0)
        if n + 1 < k:
            self.train_x = np.concatenate((self.train_x, data[(n + 1) * each:]), axis=0)
            self.train_y = np.concatenate((self.train_y, labels[(n + 1) * each:]), axis=0)
        self.test_x = data[n * each: (n + 1) * each]
        self.test_y = labels[n * each: (n + 1) * each]
        self.logger.info('train data - {}'.format(len(self.train_x)))
        self.logger.info('test data - {}'.format(len(self.test_x)))
        pass

    def load_data_by_path(self, data_path, data_len=None):
        self.dataset_x = np.empty(shape=[0, self.feature_length, self.channel])
        self.dataset_labels = np.empty(shape=[0], dtype=int)
        for class_dir in self.class_dirs:
            sub_dir_path = os.path.join(data_path, class_dir)
            if os.path.isdir(sub_dir_path) and class_dir.isdigit():
                class_index = int(class_dir)
                for file_name in os.listdir(sub_dir_path):
                    sample_x, sample_y = self.reshape(os.path.join(sub_dir_path, file_name), class_index)
                    self.dataset_x = np.concatenate((self.dataset_x, sample_x), axis=0)
                    self.dataset_labels = np.concatenate((self.dataset_labels, sample_y), axis=0)
                    if data_len is not None and len(self.dataset_x) >= data_len:
                        self.dataset_x, self.dataset_labels = self.permutation(self.dataset_x, self.dataset_labels)
                        return self.dataset_x, self.dataset_labels
        self.dataset_x, self.dataset_labels = self.permutation(self.dataset_x, self.dataset_labels)
        # self.logger.info('valid data - {}'.format(len(self.dataset_x)))
        return self.dataset_x, self.dataset_labels
        pass

    def load_data(self, k, n, split_type):
        self.logger.info('Start loading data from the path of {}'.format(self.data_path))
        if split_type == 0:
            self.split_data_by_file_num(k, n)
        else:
            self.split_data_by_sample_num(k, n)
        self.logger.info('Finish loading data from the path of {}'.format(self.data_path))

    # convert file format
    def load_lvm_data(self):
        pass



if __name__ == '__main__':
    dataset = LoadData('./data/jmu_nudt_TIME', shape=(16384, 1), logger=None)
    dataset.load_data(5, 0, split_type=1)
    pass
