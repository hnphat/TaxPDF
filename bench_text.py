"""Interleaved native PDF comparison using the local V4 snapshot and V5."""
from pathlib import Path
from tempfile import TemporaryDirectory
from statistics import median
import importlib.util
import time
import engine
import layout_word


def snapshot(name):
    spec=importlib.util.spec_from_file_location(name+'4',Path('checks/perf')/(name+'.py'))
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


if __name__=='__main__':
    old=snapshot('layout_word')
    old.core=snapshot('engine')
    engine.page_tasks.start()
    with TemporaryDirectory() as folder:
        src=Path(folder)/'input.pdf'
        with engine.pdf.open() as doc:
            for i in range(1000):
                p=doc.new_page()
                p.insert_text((50,60),f'Page number {i} of 1000',fontsize=15)
            doc.save(src)
        versions={'V4':old,'V5':layout_word}
        results={'V4':[],'V5':[]}
        for j,version in enumerate(['V5','V4','V4','V5','V5','V4']):
            mod=versions[version]
            mod.core._pages.clear()
            target=Path(folder)/f'run{j}.docx'
            t=time.perf_counter()
            cpu=time.process_time()
            mod.export(src,target,False,False,lambda *args:None)
            elapsed=time.perf_counter()-t
            print(version,round(elapsed,3),'cpu',round(time.process_time()-cpu,3),flush=True)
            results[version].append(elapsed)
            assert [p.text for p in engine.Document(target).paragraphs if p.text]==[f'Page number {i} of 1000' for i in range(1000)]
        for version,times in results.items(): print(version,median(times))
    engine.page_tasks.stop()

