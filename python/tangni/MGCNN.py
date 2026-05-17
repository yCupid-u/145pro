import os
# import cv2
import pickle
import change
import argparse
import numpy as np
import tensorflow as tf
import matplotlib.pyplot as plt
from LoadData import LoadData
from sklearn import metrics
from tensorflow import keras
from tensorflow.keras import utils
from skimage.transform import resize
from tensorflow.keras import Sequential
from sklearn.preprocessing import StandardScaler
from tensorflow.keras import backend as K
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.layers import Conv1D
from tensorflow.keras.layers import MaxPooling1D, AveragePooling1D
from tensorflow.keras.layers import Flatten
from tensorflow.keras.layers import Dense
from tensorflow.keras.layers import Dropout
from tensorflow.keras.layers import BatchNormalization
from tensorflow.keras.layers import Activation
from utis import get_logger, mkdir_recursively
# from signal_plot import time_plot
from sklearn.preprocessing import StandardScaler

os.environ["CUDA_VISIBLE_DEVICES"] = "1,2,3"


class MGCNN(LoadData):
    grad_cam_data_path = './grad-cam-data'

    heat_h = 103
    heat_w = 158
    heat_length = heat_h * heat_w

    def __init__(self, data_path, epochs=100, batch_size=16, shape=(16384, 1),
                 project_name='mg-cnn', model_save_file_name=None, class_names=None, logger=None):

        super(MGCNN, self).__init__(data_path, shape, logger)
        self.checkpoint_dir = './training/{}-model'.format(project_name)
        self.csv_logger_dir = './logs/csv/'
        self.epochs = epochs
        self.batch_size = batch_size
        self.model = None
        if model_save_file_name is None:
            self.model_save_file_name = os.path.join(self.checkpoint_dir, '{}.h5'.format(project_name))
        else:
            self.model_save_file_name = model_save_file_name
        mkdir_recursively(self.checkpoint_dir)
        mkdir_recursively(self.grad_cam_data_path)
        mkdir_recursively(self.csv_logger_dir)
        self.checkpoint_filepath_format = os.path.join(self.checkpoint_dir, 'cp-{epoch:04d}.ckpt')
        self.csvlogger_filepath = os.path.join(self.csv_logger_dir,'{}.csv'.format(project_name))
        self.project_name = project_name
        self.class_names = class_names
        self.test_label = None
        self.scaler_save_file_name = './training/{}-scaler.pkl'.format(os.path.basename(data_path))
        pass

    def create_model_cnn1(self):
        self.model = Sequential()
        self.model.add(
            Conv1D(filters=16, kernel_size=32, strides=8, input_shape=(self.feature_length, self.channel), padding='same',
                   activation='relu')
        )
        self.model.add(Dropout(0.5))
        # self.model.add(Dropout(0.5))
        self.model.add(MaxPooling1D(pool_size=2))

        self.model.add(
            Conv1D(filters=8, kernel_size=4, strides=2, padding='same',
                   activation='relu', name='last_conv_layer1'))
        self.model.add(Dropout(0.5))
        self.model.add(Dropout(0.5))
        self.model.add(MaxPooling1D(pool_size=2, name='last_conv_layer'))
        self.model.add(Flatten())
        self.model.add(Dense(self.n_classes, name='fc'))
        self.model.add(Activation('softmax'))
        opt = Adam(lr=0.0003, beta_1=0.9, beta_2=0.999, epsilon=None, decay=0.0, amsgrad=False)
        self.model.compile(loss='categorical_crossentropy', optimizer=opt,
                           metrics=['accuracy'])
        # logger.info(self.model.summary())
        # utils.plot_model(self.model, to_file='./model.png', show_shapes=True, show_layer_names=True)
        pass

    def create_model_cnn2(self):
        self.model = Sequential()
        self.model.add(
            Conv1D(filters=16, kernel_size=300, strides=50, input_shape=(self.feature_length, self.channel), padding='same',
                   activation='relu'))
        self.model.add(Dropout(0.5))
        self.model.add(MaxPooling1D(pool_size=10))

        self.model.add(
            Conv1D(filters=16, kernel_size=64, strides=12, padding='same',
                   activation='relu'))
        self.model.add(Dropout(0.5))
        self.model.add(MaxPooling1D(pool_size=4, name='last_conv_layer'))
        self.model.add(Flatten())
        self.model.add(Dense(self.n_classes, name='fc'))
        self.model.add(Activation('softmax'))
        opt = Adam(lr=0.0001, beta_1=0.9, beta_2=0.999, epsilon=None, decay=0.0, amsgrad=False)
        self.model.compile(loss='categorical_crossentropy', optimizer=opt,
                           metrics=['accuracy'])
        # logger.info(self.model.summary())
        # utils.plot_model(self.model, to_file='./model.png', show_shapes=True, show_layer_names=True)
        pass

    def create_model_cnn1_bn(self):
        self.model = Sequential()
        # self.model.add(
        #     Conv1D(filters=32, kernel_size=4, strides=2, input_shape=(self.feature_length, 1), padding='same',
        #            activation='relu'))
        self.model.add(
            Conv1D(filters=16, kernel_size=32, strides=8, input_shape=(self.feature_length, self.channel), padding='same'))
        self.model.add(Dropout(0.5))
        self.model.add(BatchNormalization())
        self.model.add(Activation('relu'))
        self.model.add(MaxPooling1D(pool_size=2))
        self.model.add(Conv1D(filters=8, kernel_size=4, strides=2, padding='same'))
        # self.model.add(Dropout(0.5))
        self.model.add(BatchNormalization())
        self.model.add(Activation('relu'))
        self.model.add(MaxPooling1D(pool_size=2, name='last_conv_layer'))
        self.model.add(Flatten())
        self.model.add(Dense(self.n_classes, name='fc'))
        self.model.add(Activation('softmax'))
        opt = Adam(lr=0.0001, beta_1=0.9, beta_2=0.999, epsilon=None, decay=0.0, amsgrad=False)
        self.model.compile(loss='categorical_crossentropy', optimizer=opt,
                           metrics=['accuracy'])

        pass

    def create_model_cnn2_bn(self):
        self.model = Sequential()
        self.model.add(
            Conv1D(filters=16, kernel_size=300, strides=4, input_shape=(self.feature_length, self.channel), padding='same'))
        self.model.add(Dropout(0.5))
        self.model.add(BatchNormalization())
        self.model.add(Activation('relu'))
        self.model.add(MaxPooling1D(pool_size=2))
        self.model.add(
            Conv1D(filters=16, kernel_size=12, strides=2, padding='same'))
        self.model.add(Dropout(0.5))
        self.model.add(BatchNormalization())
        self.model.add(Activation('relu'))
        self.model.add(MaxPooling1D(pool_size=2, name='last_conv_layer'))
        self.model.add(Flatten())
        self.model.add(Dense(self.n_classes, name='fc'))
        self.model.add(Activation('softmax'))
        opt = Adam(lr=0.0003, beta_1=0.9, beta_2=0.999, epsilon=None, decay=0.0, amsgrad=False)
        self.model.compile(loss='categorical_crossentropy', optimizer=opt,
                           metrics=['accuracy'])


        pass


    def fit(self):
        log_dir = os.path.join(
            "logs",
            "fit",
            self.project_name,
        )

        tensorborad = keras.callbacks.TensorBoard(
            log_dir=log_dir,
            histogram_freq=1,
            write_graph=True)

        ckpt = keras.callbacks.ModelCheckpoint(
            filepath=self.checkpoint_filepath_format,
            # Path where to save the model
            # The two parameters below mean that we will overwrite
            # the current checkpoint if and only if
            # the `val_loss` score has improved.
            monitor='val_loss',
            verbose=1,
            period=10)
        #
        earlystop = keras.callbacks.EarlyStopping(
            monitor='val_loss',
            min_delta=0.0001,
            patience=5,
            verbose=True)

        csv_logger = keras.callbacks.CSVLogger(
            self.csvlogger_filepath,
            separator=',',
            append=False)

        callbacks = [csv_logger, ckpt]

        index = -(len(self.train_x) // 10)
        history = self.model.fit(self.train_x[:index], self.train_y[:index],
                                 batch_size=self.batch_size,
                                 epochs=self.epochs,
                                 # We pass some validation for
                                 # monitoring validation loss and metrics
                                 # at the end of each epoch
                                 callbacks=callbacks,
                                 validation_data=(self.train_x[index:], self.train_y[index:]))
        self.model.save(self.model_save_file_name)
        return self.model, history
        pass

    def validate(self, validation_data_path, data_len=None, mode_file_name=None):
        self.model = self.load_model(mode_file_name)
        self.logger.info('Start loading data from the path of {}'.format(validation_data_path))
        v_data, v_labels = self.load_data_by_path(validation_data_path, data_len)
        self.logger.info('valid data - {}'.format(len(v_data)))
        self.logger.info('Finish loading data from the path of {}'.format(validation_data_path))
        predictions = self.model.predict(v_data)
        predict_labels = [np.argmax(one_hot) for one_hot in predictions]
        self.logger.info('{}-模型验证'.format(self.project_name))
        return self.calculate(predict_labels, v_labels)
        pass

    def validate_lvm(self, validation_data_path, data_len=None, mode_file_name=None, class_names=None):
        self.model = self.load_model(mode_file_name)
        self.logger.info('Start loading data from the path of {}'.format(self.data_path))
        v_data, v_labels = self.load_lvm_data(validation_data_path, data_len)
        self.logger.info('Finish loading data from the path of {}'.format(self.data_path))
        predictions = self.model.predict(v_data)
        predict_labels = [np.argmax(one_hot) for one_hot in predictions]
        self.logger.info("模型验证")
        predict_classname = []
        for label in predict_labels:
            predict_classname.append(self.class_names[label])
        return predict_classname
        pass

    def load_data(self, k, n, split_type=1):
        super().load_data(k, n, split_type)
        self.train_y = utils.to_categorical(self.train_y, self.n_classes)
        # self.test_y = utils.to_categorical(self.test_y, self.n_classes)
        # self.train_x, scaler = self.data_processing(self.train_x)
        # self.test_x = scaler.transform(np.squeeze(self.test_x))
        # self.test_x = np.expand_dims(self.test_x, axis=2)

    def data_processing(self, data):
        data = np.squeeze(data)
        if os.path.exists(self.scaler_save_file_name):
            scaler = pickle.load(open(self.scaler_save_file_name, 'rb'))
            data = scaler.transform(data)
        else:
            scaler = StandardScaler()
            data = scaler.fit_transform(data)
            pickle.dump(scaler, open(self.scaler_save_file_name, 'wb'))
        data = np.expand_dims(data, axis=2)
        return data, scaler

    def reshape_lvm(self, file_path, class_label):
        print(file_path)
        file = open(file_path, 'r')
        for _ in range(self.feature_length):
            line = file.readline()
            if "Comment" in line:
                break
        lvm_data = file.read()
        sample_x = lvm_data.split('\n')
        sample_x = np.array([sample_x[:self.feature_length]])
        sample_x = np.reshape(sample_x, (len(sample_x), self.feature_length, self.channel))
        sample_y = np.full(len(sample_x), class_label)
        return sample_x, sample_y

    def load_model(self, model_file_name=None):
        if model_file_name is None:
            model = tf.keras.models.load_model(self.model_save_file_name)
            # model._make_predict_function()
        else:
            model = tf.keras.models.load_model(model_file_name)
            # model._make_predict_function()
        return model
        pass

    # def predict(self, k=5, n=0):
    #     self.load_data(k, n)
    #     self.create_model()
    #     self.fit()
    #     predictions = self.model.predict(self.test_x)
    #     return predictions
    #     pass

    def evaluate(self, project_name, k=5, n=0, is_bn=False, is_cnn2=False):
        self.load_data(k, n)
        if is_bn:
            if is_cnn2:
                self.create_model_cnn2_bn()
            else:
                self.create_model_cnn1_bn()
        else:
            if is_cnn2:
                self.create_model_cnn2()
            else:
                self.create_model_cnn1()
        self.fit()
        prediction_y = self.model.predict(self.test_x)
        predict_labels = [np.argmax(one_hot) for one_hot in prediction_y]
        self.logger.info("第{}次{}模型评价指标".format(n+1, project_name))
        return self.calculate(predict_labels, self.test_y)
        pass

    def predict(self, x):
        x = np.reshape(x, (x.shape[0], x.shape[1], self.channel))
        if self.model is None:
            self.model = self.load_model()
        prediction_y = self.model.predict([x])
        value = max(prediction_y[0])
        if value < 0.51:
            return [-1]
        else:
            predict_labels = [np.argmax(one_hot) for one_hot in prediction_y]
            if self.class_names is None:
                return predict_labels
            else:
                return [self.class_names[label] for label in predict_labels]




    def detect(self, x):
        x = np.reshape(x, (x.shape[0], x.shape[1], self.channel))
        if self.model is None:
            self.model = self.load_model()
        # graph = tf.get_default_graph()
        # with graph.as_default():
        prediction_y = self.model.predict([x])
        predict_labels = [np.argmax(one_hot) for one_hot in prediction_y]
        if self.class_names is None:
            return predict_labels
        else:
            return [self.class_names[label] for label in predict_labels]

    def calculate(self, predict_labels, test_labels):
        self.logger.info("confusion_matrix")
        self.logger.info(str(metrics.confusion_matrix(test_labels, predict_labels)))
        accuracy_score = metrics.accuracy_score(test_labels, predict_labels)
        self.logger.info("accuracy_score:%s", str(accuracy_score))
        if self.n_classes == 2:
            precision_score = metrics.precision_score(test_labels, predict_labels)
            self.logger.info("precision_score:%s", str(precision_score))
            recall_score = metrics.recall_score(test_labels, predict_labels)
            self.logger.info("recall_score:%s", str(recall_score))
            f1_score = metrics.f1_score(test_labels, predict_labels)
            self.logger.info("f1_score:%s", str(f1_score))
            return accuracy_score, precision_score, recall_score, f1_score
        else:
            precision_score = metrics.precision_score(test_labels, predict_labels, average='micro')
            self.logger.info("precision_score:%s", str(precision_score))
            recall_score = metrics.recall_score(test_labels, predict_labels, average='micro')
            self.logger.info("recall_score:%s", str(recall_score))
            f1_score = metrics.f1_score(test_labels, predict_labels, average='micro')
            self.logger.info("f1_score:%s", str(f1_score))
            return accuracy_score, precision_score, recall_score, f1_score
        pass

    def plot_image(self, i, predictions_array, true_label, img):
        predictions_array, true_label, img = predictions_array, true_label[i], img[i]
        plt.grid(False)
        plt.xticks([])
        plt.yticks([])

        plt.imshow(img.reshape(self.shape), cmap=plt.cm.binary)

        predicted_label = np.argmax(predictions_array)
        if predicted_label == true_label:
            color = 'blue'
        else:
            color = 'red'

        plt.xlabel("{} {:2.0f}% ({})".format(self.class_names[predicted_label],
                                             100 * np.max(predictions_array),
                                             self.class_names[true_label]),
                   color=color)

    def k_cross_validation(self, k=5, is_bn=False, is_cnn2=False):
        evaluation = []
        for i in range(k):
            evaluation.append(self.evaluate('{}-第{}/{}折评估指标'.format(self.project_name,str(i + 1), str(k)), k, i,  is_bn=is_bn, is_cnn2=is_cnn2))
        plt.close()
        evaluation_mean = np.mean(evaluation, 0)
        return evaluation, evaluation_mean

    @staticmethod
    def normalize(x):
        # utility function to normalize a tensor by its L2 norm
        return x / (K.sqrt(K.mean(K.square(x))) + 1e-5)

    def generate_grad_cam(self, x, is_plus=False):
        if self.model is None:
            self.model = self.load_model()
        x = np.reshape(x, (x.shape[0], x.shape[1], self.channel))
        # one way
        # one_hot = self.model.predict(x)[0]
        # category_index = np.argmax(one_hot)
        # category_index = 1
        # # 取得目标分类的CNN输出值，也就是loss
        # class_output = self.model.output[:, category_index]

        # other way
        category_index = 0
        one_hot = tf.sparse_to_dense(category_index, [2], 1.0)
        fc = self.model.get_layer('fc').output
        class_output = tf.multiply(fc, one_hot)
        class_output = tf.reduce_mean(class_output)

        # 取得想要算出梯度的层的输出
        convolution_output = self.model.get_layer('last_conv_layer').output
        # 利用gradients函数，算出梯度公式
        # grads = K.gradients(class_output, convolution_output)[0]
        grads = self.normalize(K.gradients(class_output, convolution_output)[0])
        norm_grads = tf.div(grads, tf.sqrt(tf.reduce_mean(tf.square(grads))) + tf.constant(1e-5))
        # 定义计算函数（tensorflow的常见做法，与一般开发语言不同，先定义计算逻辑图，之后一起计算。）
        # gradient_function = K.function([self.model.input], [convolution_output, grads, class_output])
        gradient_function = K.function([self.model.input], [convolution_output, norm_grads, class_output, fc])
        # 根据实际的输入得出梯度张量
        output, grads_val, class_output, fc = gradient_function(x)
        output, grads_val = output[0], grads_val[0]

        if is_plus:
            grads_val = np.maximum(grads_val, 0)
        weights = np.mean(grads_val, axis=0)
        cam = np.ones(output.shape[0:1], dtype=np.float32)
        # time_plot(weights)
        # t = np.mean(weights)
        # for i in range(64):
        #     if weights[i] < t:
        #         weights[i] = 0
        # origin_cam = np.dot(output, weights)
        # time_plot(weights)
        # two_dim_plot(output)
        for i, w in enumerate(weights):
            cam += w * output[:, i]


        # time_plot(cam)
        # Passing through ReLU
        cam = np.maximum(cam, 0)
        cam = cam / np.max(cam)
        # resize_cam = calEnergy(cam)
        resize_cam = resize(cam, (self.feature_length,))
        cam = resize(cam, (self.heat_length,))
        return resize_cam, cam, category_index

    def generate_grad_cam_plus(self, x):
        return self.generate_grad_cam(
            x, True
        )

    def generate_grad_cam_two_plus(self, x):
        if self.model is None:
            self.model = self.load_model()
        x = np.reshape(x, (x.shape[0], x.shape[1], self.channel))
        # one way
        one_hot = self.model.predict(x)[0]
        category_index = np.argmax(one_hot)
        # 取得目标分类的CNN输出值，也就是loss
        class_output = self.model.output[:, category_index]

        # other way
        # one_hot = tf.sparse_to_dense(category_index, [2], 1.0)
        # fc = self.model.get_layer('fc').output
        # class_output = tf.multiply(fc, one_hot)
        # class_output = tf.reduce_mean(class_output)

        # 取得想要算出梯度的层的输出
        convolution_output = self.model.get_layer('last_conv_layer').output
        # 利用gradients函数，算出梯度公式
        grads = K.gradients(class_output, convolution_output)[0]
        two_rank_grads = K.gradients(grads, convolution_output)[0]
        three_rank_grads = K.gradients(two_rank_grads, convolution_output)[0]
        # 定义计算函数（tensorflow的常见做法，与一般开发语言不同，先定义计算逻辑图，之后一起计算。）
        gradient_function = K.function([self.model.input],
                                       [convolution_output, grads, two_rank_grads, three_rank_grads, class_output])
        # 根据实际的输入得出梯度张量
        output, grads_val, two_rank_grads_val, three_rank_grads_val, class_output = gradient_function(x)
        output, grads_val, two_rank_grads_val, three_rank_grads_val = output[0], grads_val[0], two_rank_grads_val[0], \
                                                                      three_rank_grads_val[0]

        weights = self.get_weights(output, grads_val, two_rank_grads_val, three_rank_grads_val)
        origin_cam = np.dot(output, weights)
        # Passing through ReLU
        cam = np.maximum(origin_cam, 0)
        # cam = cam / np.max(cam)
        resize_cam = resize(cam, (self.feature_length,))
        cam = resize(cam, (self.heat_length,))
        return resize_cam, cam, category_index
        pass

    @staticmethod
    def save_grad_cam(predicted_class, label_y, grad_cam, file_dir, file_name):
        file_name_format = '{}/{}.npy'
        if predicted_class == label_y:
            if not os.path.exists(file_dir):
                os.makedirs(file_dir)
            np.save(
                file_name_format.format(file_dir, file_name),
                grad_cam)
            return grad_cam
        else:
            return None

    def get_grad_cam_list(self, x, label_y, pic_name, sample_file_name):
        grad_cam_list = []
        grad_cam_list_plus = []
        grad_cam_list_two_plus = []
        i = 0
        p_file_dir = '{}/{}/class_{}'.format(self.grad_cam_data_path, pic_name, label_y)
        for x1 in x:
            grad_cam, predicted_class = self.generate_grad_cam([x1])
            grad_cam_plus, predicted_class_plus = self.generate_grad_cam_plus([x1])
            grad_cam_two_plus, predicted_class_two_plus = self.generate_grad_cam_two_plus([x1])
            file_dir = '{}/{}/sample_{}'.format(p_file_dir, sample_file_name, i)
            grad_cam = self.save_grad_cam(predicted_class, label_y, grad_cam, file_dir,
                                          sample_file_name + '_' + str(i) + '_grad_cam')
            grad_cam_plus = self.save_grad_cam(predicted_class_plus, label_y, grad_cam_plus, file_dir,
                                               sample_file_name + '_' + str(i) + '_grad_cam+')
            grad_cam_two_plus = self.save_grad_cam(predicted_class_two_plus, label_y, grad_cam_two_plus, file_dir,
                                                   sample_file_name + '_' + str(i) + '_grad_cam++')
            if grad_cam is not None:
                grad_cam_list.append(grad_cam)
            if grad_cam_plus is not None:
                grad_cam_list_plus.append(grad_cam_plus)
            if grad_cam_two_plus is not None:
                grad_cam_list_two_plus.append(grad_cam_two_plus)
            file_name_format = '{}/{}.npy'
            np.save(
                file_name_format.format(file_dir, sample_file_name + '_' + str(i)),
                x1)
            i += 1
        return grad_cam_list, grad_cam_list_plus, grad_cam_list_two_plus, p_file_dir

    @staticmethod
    def get_weights(a, grads_val, two_rank_grads_val, three_rank_grads_val):
        a = a.T
        grads_val = grads_val.T
        two_rank_grads_val = two_rank_grads_val.T
        three_rank_grads_val = three_rank_grads_val.T
        weights = []
        for k in np.arange(0, len(grads_val)):
            grads_val_k = grads_val[k]
            two_rank_val_k = two_rank_grads_val[k]
            three_rank_val_k = three_rank_grads_val[k]
            w_k = 0
            for i in np.arange(0, len(three_rank_val_k)):
                a_k_sum = np.sum(a[k] * three_rank_val_k[i])
                grads_val_k_i_relu = grads_val_k[i]
                if grads_val_k_i_relu < 0:
                    grads_val_k_i_relu = 0
                w_k += (two_rank_val_k[i] / (2 * two_rank_val_k[i] + a_k_sum)) * grads_val_k_i_relu
            weights.append(w_k)
        return np.array(weights)
        pass

    def train(self, is_bn=False, is_cnn2=False):
        self.load_data(10, 10)
        if is_bn:
            if is_cnn2:
                self.create_model_cnn2_bn()
            else:
                self.create_model_cnn1_bn()
        else:
            if is_cnn2:
                self.create_model_cnn2()
            else:
                self.create_model_cnn1()
        self.fit()

    def picture(self, x, image, pic_name='picture', threshold_percent=0.8, bar=False):
        cam, cam1, cam_predicted_class = self.generate_grad_cam(x)
        # cam_plus, cam_plus1, cam_plus_predicted_class = self.generate_grad_cam_plus(x)
        # cam_two_plus, cam_two_plus1, cam_two_plus_predicted_class = self.generate_grad_cam_two_plus(x)
        # np.save('{}/{}.npy'.format(self.grad_cam_data_path, pic_name), x[0])
        # np.save('{}/{}-grad-cam.npy'.format(self.grad_cam_data_path, pic_name), cam)
        # np.save('{}/{}-grad-cam+.npy'.format(self.grad_cam_data_path, pic_name), cam_plus)
        # np.save('{}/{}-grad-cam++.npy'.format(self.grad_cam_data_path, pic_name), cam_two_plus)
        # x1 = np.abs(x[0])
        # filtrated_cam = np.maximum(cam1, np.max(cam1) * threshold_percent)
        # cv2.imwrite('./pic0.35/{}-cam-heat-map.png'.format(pic_name), self.heat_map(filtrated_cam, image))
        # cv2.imwrite('./pic/{}-cam-plus-heat-map.png'.format(pic_name),
        #             self.heat_map(cam_plus1, image))
        # cv2.imwrite('./pic/{}-cam-two-plus-heat-map.png'.format(pic_name),
        #             self.heat_map(cam_two_plus1, image))
        # if bar:
        #     self.picture_bar(cam / np.max(cam), pic_name + '_grad_cam')
        #     # self.picture_histogram(cam, pic_name + '_grad_cam')
        #
        #     self.picture_bar(cam_plus / np.max(cam_plus), pic_name + '_grad_cam_plus')
        #     # self.picture_histogram(cam_plus, pic_name + '_grad_cam_plus')
        #
        #     if int(np.max(cam_two_plus)) == 0:
        #         new_cam_two_plus = 1
        #     else:
        #         new_cam_two_plus = np.max(cam_two_plus)
        #     self.picture_bar(cam_two_plus / new_cam_two_plus, pic_name + '_grad_cam_two_plus')
        #     # self.picture_histogram(cam_two_plus, pic_name + '_grad_cam_two_plus')
        #
        #     self.picture_bar(x1, pic_name + '_data')
        #     # self.picture_histogram(x1, pic_name + '_data')
        # plt.close()
        return cam1
        pass


    # def heat_map(self, cam, image):
    #     # create heat map
    #     # cam = cv2.resize(cam, (self.heat_w, self.heat_h), cv2.INTER_LINEAR)
    #     cam = np.reshape(cam, (self.heat_h, self.heat_w))
    #     # threshold_val = np.max(cam) * 0.8
    #     # cam = np.maximum(cam, threshold_val)
    #     # cam -= threshold_val
    #     max_val = np.max(cam)
    #     if max_val == 0:
    #         max_val = 1
    #     heat_map = cam / max_val
    #     image -= np.min(image)
    #     image = np.minimum(image, 255)
    #
    #     cam = cv2.applyColorMap(np.uint8(255 * heat_map), cv2.COLORMAP_JET)
    #     cam = np.float32(cam) + np.float32(image)
    #     cam = 255 * cam / np.max(cam)
    #     return cam
    #     pass

    def get_predictVal(self, x):
        x = np.reshape(x, (x.shape[0], x.shape[1], self.channel))
        if self.model is None:
            self.model = self.load_model()
        prediction_y = self.model.predict([x])
        return prediction_y[0]

    @staticmethod
    def picture_histogram(data, pic_name):
        plt.hist(data, bins=200)
        pic_name += '_hist'
        plt.title(pic_name)
        plt.savefig('./pic/{}.png'.format(pic_name))
        plt.clf()
        pass

    @staticmethod
    def picture_bar(data, pic_name):
        x = np.arange(0, len(data))
        y = data
        plt.bar(x, y, align='center')
        pic_name += '_bar'
        plt.title(pic_name)
        plt.savefig('./pic/{}.png'.format(pic_name))
        plt.clf()
        pass

    @staticmethod
    def picture_cam_data_bar(data, cam, pic_name):
        x = np.arange(0, len(data))
        y = data
        y2 = cam
        plt.rcParams['font.sans-serif'] = ['SimHei']
        plt.rcParams['axes.unicode_minus'] = False
        plt.rcParams.update({'font.size': 13})
        plt.rcParams['figure.figsize'] = (16.0, 9.0)
        plt.plot(x, y, label='data')
        plt.plot(x, y2, color='r', label='cam')
        plt.legend()  # 显示上面的label
        plt.xlim([0, 16384])
        plt.xlabel('Time (ns)')
        plt.ylabel('Amplitude(mV)')
        plt.title(pic_name)
        # plt.show()
        plt.savefig('./pic/{}.png'.format(pic_name))
        plt.clf()
        pass

    @staticmethod
    def depart_signal(data, cam, val):
        red_signal = []
        black_signal = []
        for i in range(len(cam)):
            if cam[i] > val:
                red_signal.append(data[i])
                black_signal.append(0)
            else:
                red_signal.append(0)
                black_signal.append(data[i])
        return np.array(red_signal), np.array(black_signal)


    def depart_signal_time(self, sample_time, filter_val):
        horpix = 1024
        verline = 768
        fs = 1e6
        # with open(path, 'r') as f:
        #     lvm_data = f.read()
        # sample_time = change.get_sample_from_lvm_v2(lvm_data, length=16384)
        resize_cam, cam, category_index = self.generate_grad_cam(sample_time, is_plus=False)
        # resize_cam, cam, category_index = self.generate_grad_cam_plus(sample_time, is_plus=True)
        # resize_cam, cam, category_index = self.generate_grad_cam_two_plus(sample_time)
        logger.info('detect as {}'.format(str(category_index)))
        # new_cam = change.map(resize_cam, 0, 1)
        sample_time = sample_time[0]
        red_signal, black_signal = self.depart_signal(sample_time, resize_cam, filter_val)
        # plot
        # time_plot(sample_time, 'sample_time')
        frequency_plot(resize_cam, 'cam')
        # time_plot(red_signal, 'red_signal')
        # time_plot(black_signal, 'black_signal')
        # reproduction(sample_time, horpix, verline, fs, pic_name='sample_time')
        # reproduction(red_signal, horpix, verline, fs, pic_name='red_signal')
        # reproduction(black_signal, horpix, verline, fs, pic_name='black_signal')
        return red_signal, black_signal, resize_cam
        # return resize_cam


    def depart_signal_fft(self, sample_time, filter_val):
        horpix = 1024
        verline = 768
        fs = 1e6
        # with open(path, 'r') as f:
        #     lvm_data = f.read()
        # sample_time = change.get_sample_from_lvm_v2(lvm_data, length=16384)
        sample_fft = np.fft.fft(sample_time)
        sample_abs = abs(sample_fft)
        resize_cam, cam, category_index = self.generate_grad_cam(sample_abs[:, :self.feature_length], is_plus=False)
        # resize_cam, cam, category_index = self.generate_grad_cam_two_plus(sample_abs[:, :self.feature_length])
        logger.info('detect as {}'.format(str(category_index)))
        cam = change.map(resize_cam, 0, 1)
        cam = np.concatenate((cam, cam[::-1]))

        sample_time = sample_time[0]
        sample_fft = sample_fft[0]
        sample_abs = sample_abs[0]
        red_signal_abs, black_signal_abs = self.depart_signal(sample_abs, cam, filter_val)
        red_signal, black_signal = self.depart_signal(sample_fft, cam, filter_val)
        red_signal = abs(np.fft.ifft(red_signal))
        black_signal = abs(np.fft.ifft(black_signal))

        # plot
        # time_plot(sample_time, 'sample_time')
        # frequency_plot(abs(np.fft.fft(sample_time)), 'sample_fft')
        # time_plot(cam, 'cam')
        # frequency_plot(red_signal_abs, 'red_signal_abs')
        # frequency_plot(black_signal_abs, 'black_signal_abs')
        #
        # time_plot(red_signal, 'red_signal')
        # time_plot(black_signal, 'black_signal')
        # np.save('./data/red.npy', red_signal)
        # np.save('./data/black.npy',black_signal)

        # reproduction(sample_time, horpix, verline, fs, pic_name='sample_time')
        # reproduction(red_signal, horpix, verline, fs, pic_name='red_signal')
        # reproduction(black_signal, horpix, verline, fs, pic_name='black_signal')
        # 模型结构问题，导致红黑信号相反，为解决
        return black_signal, red_signal, cam

    # 通过热点以及设定的阈值将原信号进行增强
    @staticmethod
    def signal_strengthen(data, cam, filter_val):
        data_strengthen = []
        for i in range(len(cam)):
            if cam[i] > filter_val:
                data_strengthen.append(data[0, i]*2)
            else:
                data_strengthen.append(data[0, i])
        return data_strengthen

# def main():
#     parser = argparse.ArgumentParser()
#     parser.add_argument('-ts', '--train_sample_dir', help='indicate train sample path')
#     parser.add_argument('-t', '--is_train', help='indicate train or not')
#     parser.add_argument('-ps', '--predict_sample_dir', help='indicate predict sample path')
#
#     args = parser.parse_args()
#     if args.train_sample_dir is None or args.predict_sample_dir is None:
#         logger.info(
#             'The  sample path is none , set positive default path to "{}".'.format('./data/sample'))
#         train_sample_dir = './data/sample'
#         predict_sample_dir = './data-new/时域-1M/predict'
#     else:
#         train_sample_dir = args.train_sample_dir
#         predict_sample_dir = args.predict_sample_dir
#     is_train = True if args.is_train is None or args.is_train.upper() == 'TRUE' else False
#     mg_cnn = MGCNN(train_sample_dir)
#     if is_train:
#         mg_cnn.train()
#     table = []
#     for val in [0.8]:
#         metric = []
#         for i in np.arange(0, 100):
#             name = 'jmuatnudt{}'.format(i)
#             x = np.load('./data/single_sample/0/{}.npy'.format(name))
#             image = cv2.imread('./data/sample_image/{}.png'.format(name))
#             cam = mg_cnn.picture(np.array([x]), image, name, val, bar=False)
#             threshold_percent, threshold_val, acc, prec, rec, f, heat_acc = calculate_heat_point(cam, name,
#                                                                                                  './data/sample_point/{}.npy'.format(
#                                                                                                      name), val)
#             metric.append([acc, prec, rec, f, heat_acc])
#         metric_mean = np.mean(metric, axis=0)
#         metric_mean = np.append(metric_mean, val)
#         np.save('./data3/emulate-metric{}.npy'.format(str(val)), metric_mean)
#         table.append(metric_mean)
#     np.save('./data3/emulate-evaluation-4conv.npy', table)
#     pass


def calculate_heat_point(cam, sample_name, sample_file_path, threshold_percent=0.4):
    max_val = np.max(cam)
    threshold_val = max_val * threshold_percent
    sample_point = np.load(sample_file_path)
    h = 103
    w = 158
    point = []
    for i in range(sample_point[0], sample_point[2]):
        for j in range(sample_point[1], sample_point[3]):
            index = i * w + j
            point.append(index)
    heat_point = np.where(cam > threshold_val)
    intersect = np.intersect1d(point, heat_point)
    union = np.union1d(point, heat_point)
    heat_acc = len(intersect) / len(union)
    logger.info('{}样本的热点图在阈值比{}下的准确率:{}'.format(sample_name, threshold_percent, heat_acc))
    tp, fn, fp, tn = confusion_matrix(np.arange(0, 16274), heat_point, point)
    acc = accuracy(tp, fn, fp, tn)
    prec = precision(tp, fn, fp, tn)
    rec = recall(tp, fn, fp, tn)
    f = f1(tp, fn, fp, tn)
    logger.info(
        '{}样本在阈值比{}下的评价指标(accuracy:{};precision:{};recall:{};f1:{})'.format(sample_name, threshold_percent, acc, prec,
                                                                            rec, f))
    return threshold_percent, threshold_val, acc, prec, rec, f, heat_acc
    pass


def confusion_matrix(all_point, heat, point):
    tp = len(np.intersect1d(point, heat))
    fn = len(np.intersect1d(point, np.setdiff1d(all_point, heat)))
    fp = len(np.intersect1d(np.setdiff1d(all_point, point), heat))
    tn = len(np.intersect1d(np.setdiff1d(all_point, point), np.setdiff1d(all_point, heat)))
    return tp, fn, fp, tn
    pass


def accuracy(tp, fn, fp, tn):
    return (tp + tn) / (tp + tn + fp + fn)
    pass


def precision(tp, fn, fp, tn):
    return tp / (tp + fp)
    pass


def recall(tp, fn, fp, tn):
    return tp / (tp + fn)
    pass


def f1(tp, fn, fp, tn):
    return (2 * tp) / (2 * tp + fp + fn)
    pass


def picture_bar(data, pic_name):
    length = len(data)
    x = np.arange(0, length)
    y = data
    plt.rcParams['font.sans-serif'] = ['SimHei']
    plt.rcParams['axes.unicode_minus'] = False
    plt.rcParams.update({'font.size': 13})
    plt.rcParams['figure.figsize'] = (16.0, 9.0)
    plt.plot(x, y, label='data')
    # plt.show()
    plt.xlim([0, length])
    plt.title(pic_name)
    plt.savefig('./{}.png'.format(pic_name))
    plt.clf()
    pass

def picture_cam_data_bar(data, cam, pic_name):
    x = np.arange(0, len(data))
    y = data
    y2 = cam
    plt.rcParams['font.sans-serif'] = ['SimHei']
    plt.rcParams['axes.unicode_minus'] = False
    plt.rcParams.update({'font.size': 13})
    plt.rcParams['figure.figsize'] = (16.0, 9.0)
    plt.plot(x, y, label='data')
    plt.plot(x, y2, color='r', label='cam')
    plt.legend()  # 显示上面的label
    plt.xlim([0, 16384])
    plt.xlabel('Time (ns)')
    plt.ylabel('Amplitude(mV)')
    plt.title(pic_name)
    # plt.show()
    plt.savefig('./{}.png'.format(pic_name))
    plt.clf()
    pass


if __name__ == '__main__':
    logger = get_logger('20231007')   # 定义log文件名，保存训练时产生的信息
    project_name = 'FL2K_TIME-ll'   # 训练生成模型的名称
    """
    定义模型，需要改动的参数
    -----------
    data_path : string
        加载训练数据的路径
    shape : tuple
        训练数据的单个样本大小，例如时域数据单个样本的I、Q两列各有50000个点，则shape=(50000, 2)
    """
    cnn = MGCNN(data_path=r'D:\WorkSpace\电磁信号\acitvaste\data\fourcable', project_name=project_name, shape=(1000, 1), logger=logger)


    # 对数据进行训练，以下两种实验方式二选一，实验时将另一种注释掉即可
    # logger.info(project_name)

    # 对数据进行一次训练，is_cnn2为True时，用于时域和频谱数据的训练，False时用于特征数据的训练。
    evaluation = cnn.evaluate(project_name=project_name, is_bn=False, is_cnn2=False)
    logger.info(evaluation)



    # # 对数据进行5折交叉验证, k=5就代表五折，做十折实验就赋10给k，一般五折就够了。
    # evaluation, evaluation_mean = cnn.k_cross_validation(k=5, is_bn=False, is_cnn2=False)
    # logger.info(evaluation)
    # logger.info(evaluation_mean)

    # # 校验
    # evaluation = cnn.validate(r'D:\WorkSpace\电磁信号\acitvaste\data\fourcable', data_len=1000)
    # logger.info(evaluation)

