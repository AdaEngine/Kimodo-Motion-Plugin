# Kimodo Motion Plugin for Ada Studio

Generate editable skeletal animation from a text description in Ada Studio on Windows. This repository ships the Kimodo panel, model setup, motion conversion, worker and Windows extension release. Ada Studio supplies the extension host, model viewport and animation library tools.

## Install the extension

1. Open a project in a Windows x64 Studio build that supports the signed animation extension format.
2. Download the matching ZIP and signing key fingerprint from [GitHub Releases](https://github.com/AdaEngine/Kimodo-Motion-Plugin/releases). In Studio, choose **File → Install Extension from File…**, select the ZIP, and compare the displayed fingerprint with the one from the release. Click **Trust Publisher and Install**.
3. Use Ubuntu on WSL 2. The distribution must be named `Ubuntu`, and `nvidia-smi` must work inside it. After you obtain access to [Meta Llama 3](https://huggingface.co/meta-llama/Meta-Llama-3-8B-Instruct), sign in with a read token in Ubuntu using `hf auth login`. See [NVIDIA's setup guide](https://research.nvidia.com/labs/sil/projects/kimodo/docs/getting_started/installation.html#set-up-hugging-face-token) for credential setup.
4. Open **Studio Tools → Kimodo** and choose **Allow and Enable**. Open the [reference humanoid GLB](https://github.com/AdaEngine/AdaEngine/blob/main/Tests/AdaAssetsTests/Fixtures/TestHumanoid.glb) and select **Plugins → Kimodo** from the top menu bar. Enter `A person takes two slow steps forward and waves once with their right hand.` and click **Generate**. The duration accepts 1 to 10 seconds and defaults to 4 seconds. Studio builds without the Plugins menu continue to open the panel under Studio Tools.
5. Preview the animation, name it, and select **Save Clip…** to write editable keys to an `.animlib` library.

The first run downloads runtime dependencies and model weights. The default configuration encodes text on the CPU and generates motion on the NVIDIA GPU.

The original preview ZIP uses an earlier package format. Replace it with a compatible release using the steps above. Existing animation libraries and model cache files can be reused. To remove the panel, select **Disable Extension**, then **Uninstall Extension** in Studio Tools. Saved clips continue to play in Studio and exported games.

## Build and test

```sh
python script/test_kimodo_worker.py
python script/test_package_kimodo_extension.py
bash -n Tools/Kimodo/launch.sh
```

The package test requires OpenSSL with Ed25519 support. The [release workflow](.github/workflows/kimodo-extension.yml) builds the pinned NVIDIA Kimodo revision, creates the ZIP, and signs its manifest. Configure the repository Actions secret `KIMODO_RELEASE_PRIVATE_KEY` and the variables `KIMODO_RELEASE_PUBLIC_KEY` and `KIMODO_MINIMUM_STUDIO_VERSION` before running the package job. A `kimodo-v` version tag creates a draft release with the signed ZIP and the SHA-256 fingerprint of the publisher key.

The extension code is licensed under the [MIT License](LICENSE). The preview release includes that notice as a separate download. The release workflow includes it in future ZIPs alongside notices for NVIDIA Kimodo and uv. Model weights are retrieved from their respective model repositories on first use.
