// Provision and run one Kimodo job on the operating system hosting Studio.
package main

import (
	"crypto/sha256"
	"encoding/json"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"strings"
)

var jobIDPattern = regexp.MustCompile(`^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$`)

func main() {
	if len(os.Args) != 2 || !filepath.IsAbs(os.Args[1]) || filepath.Base(os.Args[1]) != "request.json" {
		os.Exit(2)
	}
	request := os.Args[1]
	jobID := filepath.Base(filepath.Dir(request))
	if !jobIDPattern.MatchString(jobID) {
		os.Exit(2)
	}
	os.Exit(run(request, jobID))
}

func run(request, jobID string) int {
	launcher, err := os.Executable()
	if err != nil {
		return setupFailed(jobID)
	}
	userCache, err := os.UserCacheDir()
	if err != nil {
		return setupFailed(jobID)
	}
	packageDir := filepath.Dir(launcher)
	cache := filepath.Join(userCache, "AdaStudio", "Kimodo", runtime.GOOS+"-"+runtime.GOARCH)
	environment := filepath.Join(cache, "environments", filepath.Base(packageDir))
	if err := os.MkdirAll(cache, 0700); err != nil {
		return setupFailed(jobID)
	}

	emit(jobID, "preparingRuntime")
	uv, err := executableUV(packageDir, cache)
	if err != nil {
		return setupFailed(jobID)
	}
	setup := exec.Command(uv, "sync", "--project", packageDir, "--python", "3.12", "--managed-python", "--locked", "--no-dev", "--no-build")
	setup.Env = append(workerEnvironment(),
		"UV_PROJECT_ENVIRONMENT="+environment,
		"UV_CACHE_DIR="+filepath.Join(cache, "downloads"),
		"UV_PYTHON_INSTALL_DIR="+filepath.Join(cache, "python"),
	)
	setup.Stdout = os.Stderr
	setup.Stderr = os.Stderr
	if err := setup.Run(); err != nil {
		return setupFailed(jobID)
	}

	python := filepath.Join(environment, "bin", "python")
	if runtime.GOOS == "windows" {
		python = filepath.Join(environment, "Scripts", "python.exe")
	}
	worker := exec.Command(python, "-B", filepath.Join(packageDir, "worker.py"), request)
	worker.Env = workerEnvironment()
	worker.Stdout = os.Stdout
	worker.Stderr = os.Stderr
	if err := worker.Run(); err != nil {
		if failure, ok := err.(*exec.ExitError); ok {
			return failure.ExitCode()
		}
		return setupFailed(jobID)
	}
	return 0
}

func workerEnvironment() []string {
	var environment []string
	for _, entry := range os.Environ() {
		key, _, _ := strings.Cut(entry, "=")
		key = strings.ToUpper(key)
		if !strings.HasPrefix(key, "UV_") && key != "PYTHONPATH" && key != "PYTHONHOME" {
			environment = append(environment, entry)
		}
	}
	return environment
}

func executableUV(packageDir, cache string) (string, error) {
	if runtime.GOOS == "windows" {
		return filepath.Join(packageDir, "uv.exe"), nil
	}
	// Studio grants executable permission to the declared worker only.
	bin := filepath.Join(cache, "launchers", filepath.Base(packageDir))
	if err := os.MkdirAll(bin, 0700); err != nil {
		return "", err
	}
	installed := filepath.Join(bin, "uv")
	packaged := filepath.Join(packageDir, "uv")
	if info, err := os.Stat(installed); err == nil && info.Mode().IsRegular() && info.Mode().Perm()&0100 != 0 {
		cached, cachedError := fileDigest(installed)
		signed, signedError := fileDigest(packaged)
		if cachedError == nil && signedError == nil && cached == signed {
			return installed, nil
		}
	}
	source, err := os.Open(packaged)
	if err != nil {
		return "", err
	}
	defer source.Close()
	copy, err := os.CreateTemp(bin, "uv-*")
	if err != nil {
		return "", err
	}
	defer os.Remove(copy.Name())
	if _, err := io.Copy(copy, source); err != nil {
		copy.Close()
		return "", err
	}
	if err := copy.Close(); err != nil {
		return "", err
	}
	if err := os.Chmod(copy.Name(), 0700); err != nil {
		return "", err
	}
	if err := os.Rename(copy.Name(), installed); err != nil {
		return "", err
	}
	return installed, nil
}

func fileDigest(path string) (string, error) {
	file, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer file.Close()
	hash := sha256.New()
	if _, err := io.Copy(hash, file); err != nil {
		return "", err
	}
	return string(hash.Sum(nil)), nil
}

func setupFailed(jobID string) int {
	emit(jobID, "runtimeMissing")
	return 3
}

func emit(jobID, status string) {
	_ = json.NewEncoder(os.Stdout).Encode(map[string]any{"protocolVersion": 3, "jobID": jobID, "status": status})
}
