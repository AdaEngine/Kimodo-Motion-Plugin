# Kimodo Motion Plugin for Ada Studio

Generate editable skeletal animation from a text description in Ada Studio on Windows or Linux. The plugin ships its own [AdaScript tool](Tools/Kimodo/Kimodo.ada), [panel](Tools/Kimodo/Panel.ui), English and Russian strings, native launcher, Python worker and SOMA retargeter. Ada Studio installs the signed package and provides the viewport and animation authoring API.

## Install the extension

1. Use a Studio build that supports native signed extensions with package protocol 4. Choose the `windows-x64` or `linux-x64` ZIP from [GitHub Releases](https://github.com/AdaEngine/Kimodo-Motion-Plugin/releases). The Linux package targets glibc-based Linux x64 distributions with Ubuntu 24.04 LTS as the validation target.
2. In Studio, choose **File → Install Extension from File…** and compare the signing fingerprint with the publisher's. After installing, select Kimodo in **Studio Tools** and choose **Allow and Enable** for the current project.
3. Install an NVIDIA driver that supports CUDA 12.8 on that operating system. After obtaining access to [Meta Llama 3](https://huggingface.co/meta-llama/Meta-Llama-3-8B-Instruct), run `hf auth login` from PowerShell on Windows or a native Linux terminal. If you have uv, you can run `uvx --from huggingface-hub hf auth login`. See [NVIDIA's setup guide](https://research.nvidia.com/labs/sil/projects/kimodo/docs/getting_started/installation.html#set-up-hugging-face-token).
4. Open the [reference humanoid GLB](https://github.com/AdaEngine/Ada/blob/main/Tests/AdaAssetsTests/Fixtures/TestHumanoid.glb) or a model with the same [joint names and hierarchy](Tools/Kimodo/retarget.py) in Animator. Choose **Plugins → Kimodo**, enter `A person takes two slow steps forward and waves once with their right hand.` and set the duration to 4 seconds. The duration field accepts 1 to 10 seconds.
5. Preview the animation, name it, and select **Save Clip…** to write editable keys to an `.animlib` library.

On the first run, Kimodo provisions Python and CUDA-enabled PyTorch in the user's cache and downloads model weights. Windows uses Windows processes throughout. The default configuration encodes text on the CPU and generates motion on the NVIDIA GPU. Retrying an interrupted setup reuses verified downloads.

The [original Windows preview](https://github.com/AdaEngine/Kimodo-Motion-Plugin/releases/tag/v0.1.0-preview.1) uses an earlier package format and WSL 2. To upgrade, install a native protocol 4 ZIP from the same publisher and grant consent for each project. Kimodo uses the host's Hugging Face session and cache.

To remove Kimodo, choose **Disable Extension** and then **Uninstall Extension** in Studio Tools. Saved `.animlib` clips still play in Studio and exported games.

## Build and test

```sh
python script/test_kimodo_worker.py
python script/test_package_kimodo_extension.py
go build -o kimodo-launcher Tools/Kimodo/launch.go
```

The package test requires OpenSSL with Ed25519 support. The [release workflow](.github/workflows/kimodo-extension.yml) builds and verifies the pinned NVIDIA wheel and Python environment on Windows and Linux. It signs each archive. Configure the Actions secret `KIMODO_RELEASE_PRIVATE_KEY` and the variables `KIMODO_RELEASE_PUBLIC_KEY` and `KIMODO_MINIMUM_STUDIO_VERSION` before running the package job. A `kimodo-v` version tag creates a draft release with both signed ZIPs.

The extension code is licensed under the [MIT License](LICENSE). The preview release includes that notice as a separate download. The release workflow includes it in future ZIPs alongside notices for NVIDIA Kimodo and uv. Model weights are retrieved from their respective model repositories on first use.
