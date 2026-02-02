import torch

print('='*60)
print('PyTorch CUDA Setup Check')
print('='*60)
print(f'PyTorch Version: {torch.__version__}')
print(f'CUDA Available: {torch.cuda.is_available()}')

if torch.cuda.is_available():
    print(f'CUDA Version: {torch.version.cuda}')
    print(f'cuDNN Version: {torch.backends.cudnn.version()}')
    print(f'GPU Count: {torch.cuda.device_count()}')
    print(f'Current GPU: {torch.cuda.current_device()}')
    print(f'GPU Name: {torch.cuda.get_device_name(0)}')
    print(f'GPU Memory: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.2f} GB')
    print(f'Compute Capability: {torch.cuda.get_device_capability(0)}')
    print('='*60)
    print('Testing GPU with simple tensor operation...')
    x = torch.randn(1000, 1000).cuda()
    y = torch.randn(1000, 1000).cuda()
    z = torch.matmul(x, y)
    print(f'✓ GPU computation successful! Result shape: {z.shape}')
else:
    print('✗ CUDA is not available')
    print('Possible reasons:')
    print('  1. No NVIDIA GPU detected')
    print('  2. NVIDIA drivers not installed')
    print('  3. CUDA toolkit not installed')

print('='*60)
