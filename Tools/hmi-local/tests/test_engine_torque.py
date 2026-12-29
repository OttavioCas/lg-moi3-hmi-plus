from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

TOOLS=Path(__file__).resolve().parents[2]
PERFORMANCE=TOOLS/'hmi-local/overlay/performance/src'
MONITOR=TOOLS/'hmi-datamonitor/src'

FEED='''package moi3.datamonitor;
import java.util.*;
public class TorqueFeed {
 static SignalBook book;
 static void ok(boolean value){if(!value)throw new AssertionError();}
 public static void start(){
  TileFeed.request("test",new String[]{"sport.torque"},1000);
  Set<String> ids=SportSources.expand(TileFeed.demand(1000));
  ok(ids.containsAll(Arrays.asList("dsi.torque","rpm","dsi.pedal")));
  book=new SignalBook();TileFeed.bind(book);
  for(String id:new String[]{"dsi.torque","rpm","dsi.pedal"})book.waiting(id,"test");
 }
 public static Map<String,String> read(double torque,double rpm,double pedal,boolean valid,long now){
  book.observe("dsi.torque",torque,"?",valid,true,"test",now);
  book.observe("rpm",rpm,"?",true,true,"test",now);book.observe("dsi.pedal",pedal,"?",true,true,"test",now);
  return TileFeed.snapshot(now);
 }
 public static Map<String,String> later(long now){return TileFeed.snapshot(now);}
}'''

PROOF='''package moi3.performance;
import java.util.*;
import moi3.datamonitor.TorqueFeed;
public class TorqueProof {
 static void ok(boolean value){if(!value)throw new AssertionError();}
 static VehicleReadings.Dial dial(Map<?,?> feed){return VehicleReadings.dial(feed,VehicleReadings.CAR_TORQUE);}
 static void put(Map<String,String> f,String id,String unit,String raw){
  f.put(id+".state","VALID");f.put(id+".valid","true");f.put(id+".supported","true");f.put(id+".count","1");f.put(id+".unit",unit);f.put(id+".raw",raw);
 }
 public static void main(String[] args){
  TorqueFeed.start();
  VehicleReadings.Dial d=dial(TorqueFeed.read(214,3000,80,true,1000));
  ok(d.valid&&d.text.equals("214")&&d.unit.equals("Nm (engine)")&&d.axisMax==500);
  ok(dial(TorqueFeed.read(0,800,0,true,2000)).text.equals("0"));
  ok(!dial(TorqueFeed.read(0,3000,80,true,3000)).valid);
  ok(!dial(TorqueFeed.read(700,3000,80,true,4000)).valid);
  ok(!dial(TorqueFeed.read(150,3000,80,false,5000)).valid);
  Map<String,String> f=new HashMap<>(TorqueFeed.read(150,3000,80,true,6000));
  ok(dial(f).text.equals("150"));ok(!dial(TorqueFeed.later(17000)).valid);
  put(f,"drive.torque.sampled","normalized","90");ok(VehicleReadings.torqueSignal(f).equals("drive.torque.sampled"));
  put(f,"drive.torque","Nm","320");ok(dial(f).text.equals("320")&&dial(f).unit.equals("Nm"));
 }
}'''

class EngineTorqueTest(unittest.TestCase):
    def test_native_source_is_requested(self):
        source=(MONITOR/'moi3/datamonitor/DataMonitor.java').read_text(encoding='utf-8')
        ids=re.search(r'NATIVE_SOURCE_IDS=.*?;',source,re.S).group()
        self.assertIn('"dsi.torque"',ids)

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'),'JDK required')
    def test_dsi_torque_reaches_dial(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);feed=root/'TorqueFeed.java';proof=root/'TorqueProof.java'
            feed.write_text(FEED);proof.write_text(PROOF)
            path=str(PERFORMANCE)+':'+str(MONITOR)
            subprocess.run(['javac','--release','8','-encoding','UTF-8','-sourcepath',path,'-d',directory,str(feed),str(proof)],check=True)
            subprocess.run(['java','-Dmoi3.oncar=true','-cp',directory,'moi3.performance.TorqueProof'],check=True)
