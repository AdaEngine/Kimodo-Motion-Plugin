# Kimodo Motion Plugin for Ada Studio

Generate editable skeletal animation from a text description in Ada Studio on Windows. This repository contains the Linux worker, Windows extension packager, and release workflow. The Animator panel and the extension installer are part of the [AdaEngine editor](https://github.com/AdaEngine/AdaEngine).

## Install the extension

1. Open a Windows x64 Studio build that supports the Kimodo installer and trusts the extension's signing key.
2. Download the matching ZIP from [GitHub Releases](https://github.com/AdaEngine/Kimodo-Motion-Plugin/releases). In Studio, choose **File → Install Extension from File…**, select the ZIP, and click **Install**.
3. Use Ubuntu on WSL 2. The distribution must be named `Ubuntu`, and `nvidia-smi` must work inside it. After you obtain access to [Meta Llama 3](https://huggingface.co/meta-llama/Meta-Llama-3-8B-Instruct), sign in with a read token in Ubuntu using `hf auth login`. See [NVIDIA's setup guide](https://research.nvidia.com/labs/sil/projects/kimodo/docs/getting_started/installation.html#set-up-hugging-face-token) for credential setup.
4. Open the [reference humanoid GLB](https://github.com/AdaEngine/AdaEngine/blob/main/Tests/AdaAssetsTests/Fixtures/TestHumanoid.glb) in a Studio project. In **Animator → Generate from Text…**, enter `A person takes two slow steps forward and waves once with their right hand.` and set the duration to 4 seconds. The duration field accepts 1 to 10 seconds.
5. Preview the animation, name it, and select **Save Clip…** to write editable keys to an `.animlib` library.

The first run downloads runtime dependencies and model weights. The default configuration encodes text on the CPU and generates motion on the NVIDIA GPU.

The initial preview ZIP is signed for the local Studio build used to test this integration. Each Studio distribution must include the matching public key. The preview has verified package installation, GPU motion generation, and clip playback. Text-conditioned generation still needs an end-to-end run with authorized Llama 3 access.

## Build and test

```sh
python script/test_kimodo_worker.py
python script/test_package_kimodo_extension.py
bash -n Tools/Kimodo/launch.sh
```

The package test requires OpenSSL with Ed25519 support. The [release workflow](.github/workflows/kimodo-extension.yml) builds the pinned NVIDIA Kimodo revision, creates the ZIP, and signs its manifest. Configure the repository Actions secret `KIMODO_RELEASE_PRIVATE_KEY` and the variables `KIMODO_RELEASE_PUBLIC_KEY` and `KIMODO_MINIMUM_STUDIO_VERSION` before running the package job. The standalone Studio distribution must ship that public key. A `kimodo-v` version tag creates a draft release with the signed ZIP.

The extension code is licensed under the [MIT License](LICENSE). The preview release includes that notice as a separate download. The release workflow includes it in future ZIPs alongside notices for NVIDIA Kimodo and uv. Model weights are retrieved from their respective model repositories on first use.
