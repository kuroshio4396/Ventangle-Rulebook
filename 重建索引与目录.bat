@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在刷新交互式速查表数据...
python tools\build_quickrefs.py
echo 正在根据 data\toc.json 和 topics\ 重新生成目录、索引与搜索数据...
python tools\build_site.py
pause
