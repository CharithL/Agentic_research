# Run the repeat of Test A on Vast.ai

It takes about 2 to 3 hours and costs about US$2 to 4 (Claude's estimate). You start it with one command. The rules of the test are in [Test-A-Repeat-Plan.md](Test-A-Repeat-Plan.md).

## 1. Check the question card

Read the five parts in [the plan](Test-A-Repeat-Plan.md#the-question-card). If one of them has the wrong meaning, tell Claude before you start. After the start, the card can't be changed.

## 2. Rent the machine

1. Sign in to Vast.ai and add credit. The smallest payment is US$5. US$10 is safer, because the machine stops when the credit runs out.
2. Open [this search](https://cloud.vast.ai/create/?creator_id=62897&name=PyTorch%20%28Vast%29&gpuModelNames=a100X%2Ca100Pcie%2Ca100Sxm4&offerGpuNumMax=1&offerGpuNumMin=1&gpuRamMin=72000&machineReliabilityMin=0.99&priceInstanceTerabyteDownloadMax=5). The right template, **PyTorch (Vast)**, is already chosen. The list shows only single A100s with 80 GB, a reliability of 99% or more, and downloads for US$5 per TB or less.
3. **Type 120 into "Container Size" and press Tab.** The page starts with 16 GB, which is too small. The disk can't be made larger later.
4. Press **RENT** on the cheapest offer that has "Max CUDA" 13.0 or higher and at least 64 GB of RAM. On 24 December that one cost US$0.90 an hour.

## 3. Start the test

1. Go to **Instances** and press **Open** when the machine is ready. Your browser may warn about the certificate.
2. Open the **Jupyter Terminal**.
3. Paste this line and press Enter:

```
cd /workspace; [ -d Agentic_research ] || git clone https://github.com/CharithL/Agentic_research.git; cd Agentic_research && bash run_on_vast.sh
```

It checks the machine, downloads the two models, runs both searches and writes the report. No key and no account is needed.

You can close the page, and the test keeps running. Paste the same line again to see the progress. Come back after about 2 hours, because the machine costs money until you delete it.

## 4. When it says FINISHED

1. In Jupyter's file list, open `Agentic_research`, right-click `results_repeat.zip` and download it.
2. **Delete the machine** on the Instances page. A stopped machine still costs money for its disk.
3. Attach the zip file to your chat with Claude. It holds the report and the full log.

## If it says STOPPED

Copy the last 30 lines and paste them to Claude. The machine costs money while it waits, so delete it if you won't go on soon. Pasting the same line again continues from the saved answers, as long as the machine still exists.
