# e1.mk - the separate E1 binaries of addendum v0.12 (the registered binaries are not rebuilt). Same sources and flags
# as the registered builds (Makefile, gpu/Makefile, gpu/Makefile.4060); only the case table (common/hq_model.hpp,
# gpu/hs_gpu_host.hpp) can also read the E1 cases from results/e1/cases_e1.csv.
#   frodo:      make -f e1.mk frodo        -> build/hq_fpga_e1 (card host), build/hq_native_e1 (CPU-native)
#   Supermicro: make -f e1.mk gpu ARCH=sm_70 -> build/hs_gpu_e1
#   RTX:        make -f e1.mk gpu ARCH=sm_89 -> build/hs_gpu_e1
-include Makefile
ARCH ?= sm_70
NVCC ?= nvcc
frodo: build/hq_fpga_e1 build/hq_native_e1
gpu: build/hs_gpu_e1
build/hq_fpga_e1: host/hq_fpga.cpp host/wait_mode.hpp $(HDRS)
	@mkdir -p build
	$(CXX) -std=c++17 -O2 -march=native -ffp-contract=off -Wall $(INC) -I$(XILINX_XRT)/include $< -o $@ \
	    -L$(XILINX_XRT)/lib -lxrt_coreutil -l:libuuid.so.1 -pthread
build/hq_native_e1: cpu/hq_native.cpp $(HDRS)
	@mkdir -p build
	$(CXX) $(CPU_FLAGS) $< -o $@
build/hs_gpu_e1: gpu/hs_gpu.cu gpu/hs_gpu_core.cuh gpu/hs_gpu_host.hpp
	@mkdir -p build
	$(NVCC) -O3 -arch=$(ARCH) --use_fast_math -std=c++17 -lineinfo -Igpu gpu/hs_gpu.cu -o $@
