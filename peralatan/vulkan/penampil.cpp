// Pratinjau native Vulkan Compute. Salin hasil ke DIB Win32 untuk jendela.
#define NOMINMAX
#include <windows.h>
#include <vulkan/vulkan_core.h>
#include <vector>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <cmath>
#include <chrono>
#include <thread>
#include "shader.inc"
constexpr int W=640,H=360, jumlah=W*H, bytes=jumlah*4;
struct Pose {float phase,yaw,height,pad;};
void cek(VkResult v){
    if(v!=VK_SUCCESS)throw std::runtime_error("galat Vulkan "+std::to_string(int(v)));
}
struct Layar {
    VkInstance vk{};
    VkDevice d{};
    VkQueue q{};
    VkBuffer b{};
    VkDeviceMemory mem{};
    VkShaderModule m{};
    VkDescriptorSetLayout layout{};
    VkDescriptorPool pool{};
    VkDescriptorSet set{};
    VkPipelineLayout pl{};
    VkPipeline pipe{};
    VkCommandPool cp{};
    VkCommandBuffer cmd{};
    void* gambar=nullptr;
    void buka(){
        VkInstanceCreateInfo ci{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
        cek(vkCreateInstance(&ci,nullptr,&vk));
        uint32_t n=0;
        cek(vkEnumeratePhysicalDevices(vk,&n,nullptr));
        if(!n)throw std::runtime_error("GPU Vulkan tidak ditemukan");
        std::vector<VkPhysicalDevice> dev(n);
        cek(vkEnumeratePhysicalDevices(vk,&n,dev.data()));
        VkPhysicalDevice gpu{};uint32_t index=0;
        for(auto g:dev){
            vkGetPhysicalDeviceQueueFamilyProperties(g,&n,nullptr);
            std::vector<VkQueueFamilyProperties> props(n);
            vkGetPhysicalDeviceQueueFamilyProperties(g,&n,props.data());
            for(uint32_t i=0;i<n;++i)if(props[i].queueFlags&VK_QUEUE_COMPUTE_BIT){gpu=g;index=i;break;}
            if(gpu)break;
        }
        if(!gpu)throw std::runtime_error("antrean komputasi tidak tersedia");
        VkPhysicalDeviceProperties info;
        vkGetPhysicalDeviceProperties(gpu,&info);
        std::cout<<"Vulkan / "<<info.deviceName<<std::endl;
        float prioritas=1;
        VkDeviceQueueCreateInfo qi{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
        qi.queueFamilyIndex=index;qi.queueCount=1;qi.pQueuePriorities=&prioritas;
        VkDeviceCreateInfo di{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
        di.queueCreateInfoCount=1;di.pQueueCreateInfos=&qi;
        cek(vkCreateDevice(gpu,&di,nullptr,&d));
        vkGetDeviceQueue(d,index,0,&q);
        VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        bi.size=bytes;bi.usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
        cek(vkCreateBuffer(d,&bi,nullptr,&b));
        VkMemoryRequirements req;
        vkGetBufferMemoryRequirements(d,b,&req);
        VkPhysicalDeviceMemoryProperties types;
        vkGetPhysicalDeviceMemoryProperties(gpu,&types);
        VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
        ai.allocationSize=req.size;
        auto flags=VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
        uint32_t t=0;
        for(;t<types.memoryTypeCount;t++)
            if((req.memoryTypeBits&(1u<<t))&&(types.memoryTypes[t].propertyFlags&flags)==unsigned(flags))break;
        if(t==types.memoryTypeCount)throw std::runtime_error("memori koheren tidak tersedia");
        ai.memoryTypeIndex=t;
        cek(vkAllocateMemory(d,&ai,nullptr,&mem));cek(vkBindBufferMemory(d,b,mem,0));
        cek(vkMapMemory(d,mem,0,bytes,0,&gambar));
        VkShaderModuleCreateInfo mi{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
        mi.codeSize=sizeof(shader);mi.pCode=shader;
        cek(vkCreateShaderModule(d,&mi,nullptr,&m));
        VkDescriptorSetLayoutBinding binding{0,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,VK_SHADER_STAGE_COMPUTE_BIT,nullptr};
        VkDescriptorSetLayoutCreateInfo li{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
        li.bindingCount=1;li.pBindings=&binding;
        cek(vkCreateDescriptorSetLayout(d,&li,nullptr,&layout));
        VkDescriptorPoolSize size{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1};
        VkDescriptorPoolCreateInfo po{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
        po.poolSizeCount=1;po.pPoolSizes=&size;po.maxSets=1;
        cek(vkCreateDescriptorPool(d,&po,nullptr,&pool));
        VkDescriptorSetAllocateInfo si{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        si.descriptorPool=pool;si.descriptorSetCount=1;si.pSetLayouts=&layout;
        cek(vkAllocateDescriptorSets(d,&si,&set));
        VkDescriptorBufferInfo db{b,0,bytes};
        VkWriteDescriptorSet wr{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
        wr.dstSet=set;wr.descriptorCount=1;wr.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;wr.pBufferInfo=&db;
        vkUpdateDescriptorSets(d,1,&wr,0,nullptr);
        VkPushConstantRange range{VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof(Pose)};
        VkPipelineLayoutCreateInfo pi{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
        pi.setLayoutCount=1;pi.pSetLayouts=&layout;pi.pushConstantRangeCount=1;pi.pPushConstantRanges=&range;
        cek(vkCreatePipelineLayout(d,&pi,nullptr,&pl));
        VkComputePipelineCreateInfo ki{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
        ki.layout=pl;ki.stage.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
        ki.stage.stage=VK_SHADER_STAGE_COMPUTE_BIT;ki.stage.module=m;ki.stage.pName="main";
        cek(vkCreateComputePipelines(d,VK_NULL_HANDLE,1,&ki,nullptr,&pipe));
        VkCommandPoolCreateInfo pc{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
        pc.queueFamilyIndex=index;pc.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
        cek(vkCreateCommandPool(d,&pc,nullptr,&cp));
        VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
        ca.commandPool=cp;ca.commandBufferCount=1;
        cek(vkAllocateCommandBuffers(d,&ca,&cmd));
    }
    void render(const Pose& p){
        cek(vkResetCommandBuffer(cmd,0));
        VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        cek(vkBeginCommandBuffer(cmd,&begin));
        vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipe);
        vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pl,0,1,&set,0,nullptr);
        vkCmdPushConstants(cmd,pl,VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof p,&p);
        vkCmdDispatch(cmd,W/8,H/8,1);
        VkMemoryBarrier bar{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        bar.srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT;bar.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
        vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&bar,0,nullptr,0,nullptr);
        cek(vkEndCommandBuffer(cmd));
        VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};
        submit.commandBufferCount=1;submit.pCommandBuffers=&cmd;
        cek(vkQueueSubmit(q,1,&submit,VK_NULL_HANDLE));cek(vkQueueWaitIdle(q));
    }
    ~Layar(){
        if(d){
            vkDeviceWaitIdle(d);
            vkDestroyCommandPool(d,cp,nullptr);
            vkDestroyPipeline(d,pipe,nullptr);
            vkDestroyPipelineLayout(d,pl,nullptr);
            vkDestroyDescriptorPool(d,pool,nullptr);
            vkDestroyDescriptorSetLayout(d,layout,nullptr);
            vkDestroyShaderModule(d,m,nullptr);
            if(gambar)vkUnmapMemory(d,mem);
            vkDestroyBuffer(d,b,nullptr);
            vkFreeMemory(d,mem,nullptr);
            vkDestroyDevice(d,nullptr);
        }
        if(vk)vkDestroyInstance(vk,nullptr);
    }
};
LRESULT CALLBACK pesan(HWND w,UINT m,WPARAM k,LPARAM l){
    if(m==WM_CLOSE || (m==WM_KEYDOWN && k==VK_ESCAPE)){PostQuitMessage(0);return 0;}
    return DefWindowProcW(w,m,k,l);
}
int main(int argc,char** argv) try {
    std::ifstream f(argc>1?argv[1]:"penjelajah.m3d");std::string magic;
    if(!(f>>magic)||magic!="MHD3D1")throw std::runtime_error("pilih berkas .m3d dari Mohede");
    std::vector<Pose> aksi;
    for(Pose a{};f>>a.phase>>a.yaw>>a.height;){
        if(aksi.size()>36000 || a.height<.5 || a.height>12 || !std::isfinite(a.phase+a.yaw+a.height))throw std::runtime_error("pose tidak sah");
        a.phase*=.0174532925f;a.yaw*=.0174532925f;
        aksi.push_back(a);
    }
    if(aksi.empty()||!f.eof())throw std::runtime_error("urutan pose tidak valid");
    Layar v;v.buka();
    BITMAPINFO bi{};auto& h=bi.bmiHeader;
    h.biSize=sizeof h;h.biWidth=W;h.biHeight=-H;h.biPlanes=1;h.biBitCount=32;h.biSizeImage=bytes;
    if(argc>2 && std::string(argv[2])=="--uji"){
        unsigned long long awal=0;
        for(size_t k=0;k<aksi.size();k++){
            v.render(aksi[k]);
            if(k!=0 && k!=aksi.size()/8)continue;
            auto* p=static_cast<unsigned*>(v.gambar);
            unsigned long long sum=0;int terang=0;
            for(int i=0;i<jumlah;i++){sum=sum*31+p[i];terang+=((p[i]>>16)&255)>160;}
            if(!terang || sum==awal) throw std::runtime_error("bingkai kosong atau tidak berubah");
            awal=sum;
            std::ofstream out("pose-"+std::to_string(k)+".bmp",std::ios::binary);
            BITMAPFILEHEADER head{0x4d42,54+bytes,0,0,54};
            out.write((char*)&head,sizeof head).write((char*)&h,sizeof h).write((char*)p,bytes);
            if(!out)throw std::runtime_error("gagal menyimpan gambar uji");
            std::cout<<"Pose "<<k<<"  piksel terang "<<terang<<"\n";
        }
        std::cout<<aksi.size()<<" bingkai selesai\n";return 0;
    }
    WNDCLASSW wc{};wc.lpfnWndProc=pesan;wc.hInstance=GetModuleHandleW(nullptr);
    wc.lpszClassName=L"MohedeVulkan";wc.hCursor=LoadCursor(nullptr,IDC_ARROW);
    if(!RegisterClassW(&wc))throw std::runtime_error("gagal membuat kelas jendela");
    auto w=CreateWindowW(wc.lpszClassName,L"Mohede  /  Penjelajah Vulkan",WS_OVERLAPPEDWINDOW|WS_VISIBLE,
                         CW_USEDEFAULT,CW_USEDEFAULT,980,590,nullptr,nullptr,wc.hInstance,nullptr);
    if(!w)throw std::runtime_error("jendela tidak tersedia");
    MSG msg{};
    for(size_t i=0;;i++){
        auto t=std::chrono::steady_clock::now();
        while(PeekMessageW(&msg,nullptr,0,0,PM_REMOVE)){
            if(msg.message==WM_QUIT){DestroyWindow(w);return 0;}
            TranslateMessage(&msg);DispatchMessageW(&msg);
        }
        v.render(aksi[i%aksi.size()]);
        RECT rect;GetClientRect(w,&rect);auto dc=GetDC(w);
        StretchDIBits(dc,0,0,rect.right,rect.bottom,0,0,W,H,v.gambar,&bi,DIB_RGB_COLORS,SRCCOPY);
        ReleaseDC(w,dc);
        std::this_thread::sleep_until(t+std::chrono::milliseconds(33));
    }
} catch(const std::exception& e){std::cerr<<"Mohede Vulkan: "<<e.what()<<"\n";return 1;}
