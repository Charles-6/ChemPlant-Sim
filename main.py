from __future__ import annotations
import sys, json, os, time, re
from pathlib import Path
from PySide6.QtCore import Qt, QPointF, QSize, QFileSystemWatcher, QTimer
from PySide6.QtGui import QPixmap, QBrush, QColor, QPen, QPainter, QAction, QImageReader, QPixmapCache, QIcon
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QHBoxLayout,QVBoxLayout,QGridLayout,
    QLabel,QLineEdit,QListWidget,QListWidgetItem,QPushButton,QSplitter,QGraphicsView,QGraphicsScene,
    QGraphicsItem,QGraphicsPixmapItem,QGraphicsRectItem,QGraphicsTextItem,QGraphicsLineItem,QFormLayout,QDoubleSpinBox,
    QComboBox,QFileDialog,QMessageBox,QGroupBox,QScrollArea,QInputDialog)
ROOT=Path(__file__).resolve().parent

class EquipmentNode(QGraphicsRectItem):
    def __init__(self,node,asset_path):
        super().__init__(0,0,150,190); self.node=node; self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable|QGraphicsItem.GraphicsItemFlag.ItemIsSelectable|QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setPos(node.get('x',50),node.get('y',50)); self.setBrush(QBrush(QColor('#172a37'))); self.setPen(QPen(QColor('#66879a'),2)); self.setZValue(3)
        self.pix=QGraphicsPixmapItem(self); self.pix.setPos(8,8); self.pix.setZValue(1); self.set_image(asset_path)
        self.label=QGraphicsTextItem(node['name'],self); self.label.setDefaultTextColor(QColor('#f0f5f7')); self.label.setTextWidth(134); self.label.setPos(8,151); self.label.setZValue(2)
        self.sub=QGraphicsTextItem(f"{node.get('power_kw',0):g} kW",self); self.sub.setDefaultTextColor(QColor('#91b8c7')); self.sub.setPos(8,172); self.sub.setZValue(2)
    def set_image(self,path):
        pix=QPixmap()
        if path and Path(path).exists():
            reader=QImageReader(str(path)); reader.setAutoTransform(True)
            image=reader.read()
            if not image.isNull(): pix=QPixmap.fromImage(image)
        if not pix.isNull(): self.pix.setPixmap(pix.scaled(134,132,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        else: self.pix.setPixmap(QPixmap())
    def itemChange(self,change,value):
        if change==QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.node['x']=self.pos().x(); self.node['y']=self.pos().y()
        return super().itemChange(change,value)

class PlantView(QGraphicsView):
    def __init__(self,window):
        super().__init__(); self.window=window; self.scene=QGraphicsScene(0,0,2200,1100); self.setScene(self.scene); self.setRenderHint(QPainter.RenderHint.Antialiasing); self.setBackgroundBrush(QColor('#0b151d')); self.setDragMode(QGraphicsView.DragMode.RubberBandDrag); self.nodes={}; self.connect_mode=False; self.first=None; self.setMinimumSize(650,500)
        self.scene.selectionChanged.connect(self.window.selection_changed)
    def draw_grid(self):
        self.scene.setBackgroundBrush(QBrush(QColor('#0b151d')))
        pen=QPen(QColor('#203441')); pen.setWidth(1)
        for x in range(0,2200,40): self.scene.addLine(x,0,x,1100,pen).setZValue(-10)
        for y in range(0,1100,40): self.scene.addLine(0,y,2200,y,pen).setZValue(-10)
    def rebuild(self):
        self.scene.clear(); self.nodes={}; self.draw_grid()
        for p in self.window.project.get('pipes',[]):
            a=self.window.node_by_id(p['a']); b=self.window.node_by_id(p['b'])
            if a and b:
                line=self.scene.addLine(a.get('x',0)+75,a.get('y',0)+95,b.get('x',0)+75,b.get('y',0)+95,QPen(QColor('#68b7c8'),4)); line.setZValue(1)
        for n in self.window.project.get('nodes',[]):
            item=self.window.make_node_item(n); self.scene.addItem(item); self.nodes[n['id']]=item
    def mousePressEvent(self,event):
        if self.connect_mode and event.button()==Qt.MouseButton.LeftButton:
            item=self.itemAt(event.position().toPoint()); node=None
            while item:
                if isinstance(item,EquipmentNode): node=item; break
                item=item.parentItem()
            if node:
                if self.first is None: self.first=node.node['id']; self.window.statusBar().showMessage('请选择管线终点设备')
                elif self.first!=node.node['id']:
                    pair={'a':self.first,'b':node.node['id']}
                    if pair not in self.window.project['pipes'] and {'a':pair['b'],'b':pair['a']} not in self.window.project['pipes']: self.window.project['pipes'].append(pair)
                    self.first=None; self.connect_mode=False; self.window.connect_btn.setChecked(False); self.rebuild(); self.window.update_metrics()
            return
        super().mousePressEvent(event)

from asset_matcher import normalize_keyword as _norm_keyword, aliases_for, search_terms_for, best_asset_match, VOCABULARY

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('化工厂流程模拟与布置系统'); self.resize(1600,950)
        self.setWindowIcon(QIcon(str(ROOT/'assets'/'icon.ico')))
        self.catalog=json.load(open(ROOT/'equipment_catalog.json',encoding='utf8')); self.assets_root=ROOT/'assets'; self.project={'version':1,'nodes':[],'pipes':[],'custom_paths':[]}; self.counter=0; self.current=None; self.asset_index={}; self.refresh_assets()
        root=QWidget(); self.setCentralWidget(root); layout=QHBoxLayout(root); split=QSplitter(); layout.addWidget(split)
        # catalog
        left=QWidget(); lv=QVBoxLayout(left); lv.addWidget(QLabel('<h2>设备库</h2>')); self.search=QLineEdit(); self.search.setPlaceholderText('搜索设备、物料（支持中英文关键词）…'); self.search.textChanged.connect(self.populate_catalog); lv.addWidget(self.search)
        self.category=QComboBox(); self.category.addItems([c['category'] for c in self.catalog]); self.category.currentTextChanged.connect(self.populate_catalog); lv.addWidget(self.category)
        self.list=QListWidget(); self.list.setIconSize(QSize(72,62)); self.list.itemDoubleClicked.connect(self.add_selected); lv.addWidget(self.list,1)
        add=QPushButton('＋ 添加到厂区'); add.clicked.connect(self.add_selected); lv.addWidget(add)
        refresh=QPushButton('↻ 刷新图片资源'); refresh.clicked.connect(self.refresh_assets); lv.addWidget(refresh)
        split.addWidget(left)
        # center
        center=QWidget(); cv=QVBoxLayout(center); toolbar=QHBoxLayout()
        for label,fn in [('加载示例',self.load_demo),('连接管线',self.toggle_connect),('删除',self.delete_selected),('复制',self.duplicate_selected),('保存项目',self.save_project),('打开项目',self.open_project),('运行检查',self.run_checks)]:
            b=QPushButton(label); b.clicked.connect(fn); toolbar.addWidget(b)
            if label=='连接管线': self.connect_btn=b; b.setCheckable(True)
        cv.addLayout(toolbar); self.view=PlantView(self); cv.addWidget(self.view,1)
        self.metrics=QLabel('设备：0 | 管线：0 | 装机功率：0 kW | 状态：待机'); cv.addWidget(self.metrics)
        self.log=QListWidget(); self.log.setMaximumHeight(115); cv.addWidget(self.log); split.addWidget(center)
        # inspector
        right=QWidget(); rv=QVBoxLayout(right); rv.addWidget(QLabel('<h2>设备属性</h2>')); self.inspector_title=QLabel('未选择设备'); rv.addWidget(self.inspector_title)
        self.form=QFormLayout(); self.flow=QDoubleSpinBox(); self.flow.setRange(0,1e6); self.flow.setSuffix(' m³/h'); self.temp=QDoubleSpinBox(); self.temp.setRange(-273,3000); self.temp.setSuffix(' °C'); self.pressure=QDoubleSpinBox(); self.pressure.setRange(0,1e5); self.pressure.setSuffix(' bar'); self.capacity=QDoubleSpinBox(); self.capacity.setRange(0,1e9); self.capacity.setSuffix(' %'); self.material=QComboBox(); self.material.addItems(['碳钢','304不锈钢','316L不锈钢','搪玻璃','聚四氟乙烯衬里','其他']); self.status=QComboBox(); self.status.addItems(['待机','运行中','检修','停机'])
        for label,w in [('流量',self.flow),('温度',self.temp),('压力',self.pressure),('负荷',self.capacity),('材质',self.material),('运行状态',self.status)]: self.form.addRow(label,w)
        rv.addLayout(self.form); apply=QPushButton('应用属性'); apply.clicked.connect(self.apply_properties); rv.addWidget(apply); self.description=QLabel('请在画布中选择一个设备。'); self.description.setWordWrap(True); rv.addWidget(self.description); rv.addStretch(); split.addWidget(right); split.setSizes([300,950,300])
        self.view.rebuild(); self.populate_catalog(); self.update_metrics(); self.logmsg('化工厂桌面版已启动。当前仅支持概念性流程检查，尚未集成物理过程求解器。')
        self.watcher=QFileSystemWatcher(); self._watch_assets(); self.timer=QTimer(self); self.timer.timeout.connect(self.check_asset_changes); self.timer.start(1500)
    def logmsg(self,s): self.log.addItem(time.strftime('%H:%M:%S')+'  '+s); self.log.scrollToBottom()
    def refresh_assets(self):
        # 重新扫描本地图片；保留有效的人工分配照片，再用结构化中英术语库匹配未分配图片。
        QPixmapCache.clear()
        self.asset_index={}
        all_files=sorted(p for p in self.assets_root.rglob('*') if p.is_file() and p.suffix.lower() in ('.jpg','.jpeg','.png','.webp'))
        for p in all_files: self.asset_index[p.name.casefold()]=p
        self.resolved_images={}; self.asset_match_audit=[]
        entries=[item for cat in self.catalog for item in cat['items']]
        used=set()
        # 第一轮：保留有效的已上传照片；同一文件只允许分配一次。
        for item in entries:
            rel=item.get('image','')
            path=(ROOT/rel).resolve() if rel else None
            if path and path.is_file() and item.get('image_status')=='uploaded-photo' and path not in used:
                self.resolved_images[item['name']]=path; used.add(path)
                self.asset_match_audit.append({'设备':item['name'],'图片':str(path.relative_to(ROOT)),'匹配方式':'目录原始分配','得分':'','命中词':''})
        # 第二轮：只接受有充分证据的中英文文件名匹配，不用“同类设备”猜图。
        for item in entries:
            if item['name'] in self.resolved_images: continue
            best, score, hits = best_asset_match(item, all_files, used)
            if best is not None:
                resolved=best.resolve(); self.resolved_images[item['name']]=resolved; used.add(resolved)
                self.asset_match_audit.append({'设备':item['name'],'图片':str(resolved.relative_to(ROOT)),'匹配方式':'中英术语匹配','得分':score,'命中词':'、'.join(hits)})
            else:
                old=(ROOT/item.get('image','')).resolve() if item.get('image') else None
                if old and old.is_file() and old not in used:
                    self.resolved_images[item['name']]=old; used.add(old)
                    self.asset_match_audit.append({'设备':item['name'],'图片':str(old.relative_to(ROOT)),'匹配方式':'专属占位图','得分':'','命中词':''})
                else:
                    self.asset_match_audit.append({'设备':item['name'],'图片':'','匹配方式':'未找到唯一图片','得分':'','命中词':''})
        # 输出可复核审计表，便于检查新加入的中英文图片文件名。
        try:
            import csv
            with (ROOT/'asset_match_audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=['设备','图片','匹配方式','得分','命中词']); writer.writeheader(); writer.writerows(self.asset_match_audit)
            with (ROOT/'asset_match_audit.json').open('w',encoding='utf-8') as f:
                json.dump({'total':len(entries),'assigned':sum(bool(x['图片']) for x in self.asset_match_audit),'unique_paths':len({x['图片'] for x in self.asset_match_audit if x['图片']}),'items':self.asset_match_audit},f,ensure_ascii=False,indent=2)
        except OSError:
            pass
        if hasattr(self,'list'): self.populate_catalog()
        if hasattr(self,'view'): self.view.rebuild()
        if hasattr(self,'watcher'): self._watch_assets()
    def _watch_assets(self):
        dirs=[str(p) for p in self.assets_root.rglob('*') if p.is_dir()]
        files=[str(p) for p in self.assets_root.rglob('*') if p.is_file() and p.suffix.lower() in ('.jpg','.jpeg','.png','.webp')]
        current_dirs=set(self.watcher.directories()); current_files=set(self.watcher.files())
        add_dirs=[d for d in dirs if d not in current_dirs]; add_files=[f for f in files if f not in current_files]
        if add_dirs: self.watcher.addPaths(add_dirs)
        if add_files: self.watcher.addPaths(add_files)
        if not getattr(self,'_watch_connected',False):
            self.watcher.directoryChanged.connect(self._asset_event); self.watcher.fileChanged.connect(self._asset_event); self._watch_connected=True
    def _asset_event(self,*a): self._asset_dirty=time.time()
    def check_asset_changes(self):
        if getattr(self,'_asset_dirty',0) and time.time()-self._asset_dirty>.7:
            self._asset_dirty=0; self.refresh_assets(); self.logmsg('检测到图片资源变化，已重新加载缩略图和画布图片。')
    def find_image(self,item):
        path=self.resolved_images.get(item.get('name',''))
        return path if path and Path(path).is_file() else None
    def populate_catalog(self):
        if not hasattr(self,'list'): return
        self.list.clear(); cat=next((c for c in self.catalog if c['category']==self.category.currentText()),self.catalog[0]); q=_norm_keyword(self.search.text())
        for item in cat['items']:
            if q and q not in _norm_keyword(' '.join(str(v) for v in item.values())+' '+search_terms_for(item)): continue
            image_path=self.find_image(item); icon=QPixmap()
            if image_path:
                reader=QImageReader(str(image_path)); reader.setAutoTransform(True); image=reader.read()
                if not image.isNull(): icon=QPixmap.fromImage(image)
            li=QListWidgetItem(item['name']+'  ·  '+item['spec']);
            if not icon.isNull(): li.setIcon(__import__('PySide6.QtGui',fromlist=['QIcon']).QIcon(icon.scaled(72,62,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)))
            li.setData(Qt.ItemDataRole.UserRole,item); self.list.addItem(li)
    def add_selected(self,*args):
        # The clicked(bool) signal may pass a value; always resolve the active row here.
        li=self.list.currentItem()
        if li is None and self.list.currentRow() >= 0:
            li=self.list.item(self.list.currentRow())
        if li is None:
            self.statusBar().showMessage('请先在设备库中选择一个设备。', 4000)
            self.logmsg('未添加设备：请先在设备库中选择设备。')
            return
        item=li.data(Qt.ItemDataRole.UserRole)
        if not isinstance(item,dict) or 'name' not in item:
            self.statusBar().showMessage('所选设备条目无效。', 4000)
            return
        self.counter+=1
        n={'id':f'E{self.counter:04d}',**item,
           'x':80+(len(self.project['nodes'])%5)*185,
           'y':80+(len(self.project['nodes'])//5)*220,
           'flow':50,'temp':25,'pressure':1,'capacity':100,
           'material':'碳钢','status':'待机'}
        self.project['nodes'].append(n)
        self.view.rebuild()
        self.update_metrics()
        self.select_node(n)
        self.logmsg('已放置设备：'+n['name'])
        self.statusBar().showMessage('已添加：'+n['name']+' 至厂区。', 3000)
    def make_node_item(self,n):
        item=EquipmentNode(n,self.find_image(n)); return item
    def node_by_id(self,i): return next((n for n in self.project['nodes'] if n['id']==i),None)
    def selection_changed(self):
        items=self.view.scene.selectedItems()
        if items and isinstance(items[0],EquipmentNode): self.select_node(items[0].node)
    def select_node(self,n):
        self.current=n; self.inspector_title.setText(f"{n['name']} · {n['id']}"); self.description.setText(n.get('description','')+'\n'+n.get('spec',''))
        for w,k in [(self.flow,'flow'),(self.temp,'temp'),(self.pressure,'pressure'),(self.capacity,'capacity')]: w.blockSignals(True); w.setValue(float(n.get(k,0))); w.blockSignals(False)
        self.material.setCurrentText({'Carbon steel':'碳钢','Stainless steel 304':'304不锈钢','Stainless steel 316L':'316L不锈钢','Glass-lined steel':'搪玻璃','PTFE-lined':'聚四氟乙烯衬里','Other':'其他'}.get(n.get('material','碳钢'),n.get('material','碳钢'))); self.status.setCurrentText({'Standby':'待机','Running':'运行中','Maintenance':'检修','Offline':'停机'}.get(n.get('status','待机'),n.get('status','待机'))) 
    def apply_properties(self):
        if not self.current: return
        n=self.current
        for w,k in [(self.flow,'flow'),(self.temp,'temp'),(self.pressure,'pressure'),(self.capacity,'capacity')]: n[k]=w.value()
        n['material']=self.material.currentText(); n['status']=self.status.currentText(); self.view.rebuild(); self.update_metrics(); self.logmsg('已更新：'+n['name'])
    def toggle_connect(self,*args): self.view.connect_mode=not self.view.connect_mode; self.view.first=None; self.connect_btn.setChecked(self.view.connect_mode); self.statusBar().showMessage('依次点击管线起点和终点设备' if self.view.connect_mode else '就绪')
    def delete_selected(self):
        items=self.view.scene.selectedItems()
        if not items or not isinstance(items[0],EquipmentNode): return
        ident=items[0].node['id']; self.project['nodes']=[n for n in self.project['nodes'] if n['id']!=ident]; self.project['pipes']=[p for p in self.project['pipes'] if ident not in (p['a'],p['b'])]; self.current=None; self.view.rebuild(); self.update_metrics(); self.logmsg('已删除：'+ident)
    def duplicate_selected(self):
        items=self.view.scene.selectedItems()
        if not items or not isinstance(items[0],EquipmentNode): return
        n=dict(items[0].node); self.counter+=1; n['id']=f'E{self.counter:04d}'; n['x']+=35; n['y']+=35; self.project['nodes'].append(n); self.view.rebuild(); self.update_metrics()
    def update_metrics(self):
        ns=self.project['nodes']; self.metrics.setText(f"设备：{len(ns)}  |  管线：{len(self.project['pipes'])}  |  装机功率：{sum(n.get('power_kw',0) for n in ns):g} kW  |  状态：{'运行中' if any(n.get('status') in ('运行中','Running') for n in ns) else '待机'}")
    def run_checks(self):
        ns=self.project['nodes']; pipes=self.project['pipes']
        if not ns: self.logmsg('厂区画布为空。'); return
        connected={v for p in pipes for v in (p['a'],p['b'])}; isolated=[n['name'] for n in ns if n['id'] not in connected]
        self.logmsg(f'概念性检查：{len(ns)} 台设备，{len(pipes)} 条管线，额定装机功率 {sum(n.get("power_kw",0) for n in ns):g} kW。')
        self.logmsg('未连接设备：'+('、'.join(isolated) if isolated else '无'))
        self.logmsg('注意：当前版本尚非物理过程求解器，未计算物料/能量衡算、相平衡或反应动力学。')
    def load_demo(self,*args):
        wanted=['原料罐','离心泵','搅拌釜','板式换热器','板式塔','冷却结晶器','离心过滤机','厢式干燥器','成品仓']; allitems=[i for c in self.catalog for i in c['items']]
        self.project={'version':1,'nodes':[],'pipes':[],'custom_paths':[]}; ids=[]
        for j,name in enumerate(wanted):
            it=next((x for x in allitems if x['name']==name),None)
            if not it: continue
            n={'id':f'D{j+1:03d}',**it,'x':55+j*190,'y':120+(j%3)*95,'flow':65,'temp':35,'pressure':1.2,'capacity':100,'material':'316L不锈钢','status':'待机'}; self.project['nodes'].append(n); ids.append(n['id'])
        self.project['pipes']=[{'a':a,'b':b} for a,b in zip(ids,ids[1:])]; self.view.rebuild(); self.update_metrics(); self.logmsg('已加载示例工艺流程。')
    def save_project(self):
        path,_=QFileDialog.getSaveFileName(self,'保存厂区项目','plant-project.json','JSON 文件 (*.json)')
        if path:
            for n in self.project['nodes']:
                if n.get('image','').startswith('assets/'): pass
            json.dump(self.project,open(path,'w',encoding='utf8'),ensure_ascii=False,indent=2); self.logmsg('已保存：'+path)
    def open_project(self):
        path,_=QFileDialog.getOpenFileName(self,'打开厂区项目','','JSON 文件 (*.json)')
        if path:
            try:
                obj=json.load(open(path,encoding='utf8')); assert isinstance(obj.get('nodes'),list) and isinstance(obj.get('pipes'),list);
                for node in obj['nodes']:
                    node['material']={'Carbon steel':'碳钢','Stainless steel 304':'304不锈钢','Stainless steel 316L':'316L不锈钢','Glass-lined steel':'搪玻璃','PTFE-lined':'聚四氟乙烯衬里','Other':'其他'}.get(node.get('material'),node.get('material','碳钢'))
                    node['status']={'Standby':'待机','Running':'运行中','Maintenance':'检修','Offline':'停机'}.get(node.get('status'),node.get('status','待机'))
                self.project=obj; self.counter=len(obj['nodes']); self.current=None; self.view.rebuild(); self.update_metrics(); self.logmsg('已打开：'+path)
            except Exception as e: QMessageBox.warning(self,'打开失败',str(e))

def main():
    if sys.platform=='win32':
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('ChemPlant.Simulator')
        except Exception:
            pass
    app=QApplication(sys.argv); app.setStyle('Fusion')
    app.setApplicationName('化工厂流程模拟与布置系统')
    app.setApplicationVersion('1.0')
    app.setWindowIcon(QIcon(str(ROOT/'assets'/'icon.ico')))
    w=MainWindow(); w.show(); sys.exit(app.exec())
if __name__=='__main__': main()
