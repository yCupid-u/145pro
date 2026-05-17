import torch
import torch.nn as nn


class ModelCNN1(nn.Module):
    def __init__(self, in_channels=1, num_classes=4):
        """
        PyTorch model with an Adaptive Pooling layer to handle variable input lengths.

        Args:
            in_channels (int): Number of input channels.
            num_classes (int): Number of output classes.
        """
        super(ModelCNN1, self).__init__()

        self.features1 = nn.Sequential(
            nn.Conv1d(in_channels=in_channels, out_channels=16, kernel_size=32, stride=8, padding=15),
            nn.ReLU(),
            nn.Dropout(p=0.5),
            nn.MaxPool1d(kernel_size=2)
        )

        self.features2 = nn.Sequential(
            nn.Conv1d(in_channels=16, out_channels=8, kernel_size=4, stride=2, padding=1),
            nn.ReLU(),
            nn.Dropout(p=0.5),
            nn.Dropout(p=0.5),
            nn.MaxPool1d(kernel_size=2)
        )

        # =========== 【CORE MODIFICATION】 ===========
        # 1. Add an Adaptive Average Pooling layer.
        # This layer will take the output from the convolutional blocks and resize its
        # length dimension to a fixed size of 1, regardless of the input's original length.
        # The output shape will be (batch_size, 8, 1).
        self.adaptive_pool = nn.AdaptiveAvgPool1d(output_size=1)
        # ============================================

        self.classifier = nn.Sequential(
            nn.Flatten(),
            # =========== 【CORE MODIFICATION】 ===========
            # 2. Replace LazyLinear with a standard Linear layer.
            # Since the adaptive pool guarantees the input size, we can now define
            # the 'in_features' explicitly. The input will be the number of output channels
            # from the last conv block (which is 8).
            nn.Linear(in_features=8, out_features=num_classes),
            # ============================================
        )

    def forward(self, x):
        """
        Defines the forward pass of the model.
        """
        x = self.features1(x)
        x = self.features2(x)
        # Apply adaptive pooling before the classifier
        x = self.adaptive_pool(x)
        x = self.classifier(x)
        return x


# --- Example Usage (demonstrating flexibility) ---
if __name__ == '__main__':
    channel = 1
    num_classes = 4
    batch_size = 32

    # Instantiate the model
    model = ModelCNN1(in_channels=channel, num_classes=num_classes)
    print("\n--- PyTorch Model Architecture ---")
    print(model)

    # --- Test with DIFFERENT feature lengths ---
    print("\n--- Testing with different input lengths ---")

    # Test 1: Length used during training (e.g., 100000)
    input_long = torch.randn(batch_size, channel, 100000)
    output_long = model(input_long)
    print(f"Input shape (long):  {input_long.shape} -> Output shape: {output_long.shape}")

    # Test 2: Length that caused the error (10000)
    input_short = torch.randn(batch_size, channel, 10000)
    output_short = model(input_short)
    print(f"Input shape (short): {input_short.shape} -> Output shape: {output_short.shape}")

    # Notice both inputs produce a valid output of the same shape.