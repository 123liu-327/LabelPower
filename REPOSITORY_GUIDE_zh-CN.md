# LabelPaw 本地仓库与远程上传说明

这份文档用于管理当前项目仓库：源码、界面、测试和说明文档可以提交到远程仓库；模型权重、个人数据集、缓存和本机临时文件不上传。

## 当前仓库

- 本地目录：`D:\Ros_test\LabelPaw`
- 远程仓库：`https://github.com/luohuabuxiema/LabelPaw.git`
- 默认分支：`main`

## 不上传的内容

以下内容已通过 `.gitignore` 排除，不会进入 Git 提交：

- 模型权重目录：`labelpaw/weights/`
- 常见模型文件：`*.pt`、`*.pth`、`*.onnx`、`*.engine`、`*.safetensors`
- Python 缓存：`__pycache__/`、`*.pyc`、`.pytest_cache/`
- 本地虚拟环境：`.venv/`、`venv/`、`env/`
- 本地数据集和训练输出：`datasets/`、`runs/`、`outputs/`、`yolotest/`
- 本机配置和临时文件：`.env*`、`*.log`、`*.tmp`、`*.bak`

当前模型文件应继续保留在本机，例如：

```text
labelpaw/weights/sam_weights/sam2.1_hiera_base_plus.pt
labelpaw/weights/sam_weights/sam3.pt
```

如果换一台电脑运行项目，需要手动重新下载官方模型，并放回对应目录。仓库本身只保存加载模型的代码，不保存大模型文件。

## 日常提交流程

1. 查看当前变化：

   ```powershell
   git status --short
   ```

2. 确认模型没有被 Git 跟踪：

   ```powershell
   git status --short labelpaw/weights
   git ls-files labelpaw/weights
   ```

   第二条命令没有输出就是安全的。

3. 暂存源码和文档：

   ```powershell
   git add .
   ```

4. 再次检查暂存内容，确认没有模型权重：

   ```powershell
   git diff --cached --name-only
   ```

5. 提交：

   ```powershell
   git commit -m "Update LabelPaw project"
   ```

6. 推送到远程：

   ```powershell
   git push origin main
   ```

## 安全检查建议

在每次推送前，建议至少做这几项检查：

```powershell
git status --short
git ls-files labelpaw/weights
git diff --check
```

如果环境可用，也建议运行测试：

```powershell
C:\Users\Anconda\envs\luohualabel\python.exe -m unittest discover -s tests -v
```

## 如果模型被误加入暂存区

如果还没有提交，可以从暂存区移除，但保留本地模型文件：

```powershell
git restore --staged labelpaw/weights
```

如果模型已经进入历史提交，不要直接推送，需要先清理 Git 历史。大模型一旦进远程仓库，后续处理会比较麻烦。

## 协作约定

- 项目代码、UI、测试、说明文档：可以上传。
- 官方模型权重、个人数据集、训练结果、本机缓存：只保留本地。
- 新增模型时优先放入 `labelpaw/weights/`，不要放在源码目录根部。
- 远程仓库只作为代码仓库，不作为模型文件或数据集存储仓库。
