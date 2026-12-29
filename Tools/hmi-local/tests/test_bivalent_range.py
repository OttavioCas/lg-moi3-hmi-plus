from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

TOOLS=Path(__file__).resolve().parents[2]
PERFORMANCE=TOOLS/'hmi-local/overlay/performance'
MONITOR=TOOLS/'hmi-datamonitor/src'

FEED='''package moi3.datamonitor;
import java.util.*;
public class RangeFeed {
 static final String[] IDS={"range.fuel","range.electric","range.primaryEngine","range.secondaryEngine"};
 public static Map<String,String> read(Integer first,Integer second,Integer primary,Integer secondary){
  SignalBook book=new SignalBook();TileFeed.bind(book);
  Integer[] values={first,second,primary,secondary};
  for(int i=0;i<4;i++){book.define(IDS[i],IDS[i],"test");book.observeSubscription(IDS[i],values[i],i<2?"km":"type",values[i]!=null,"test",1000);}
  // Both are sent once; they must not go stale.
  return TileFeed.snapshot(600000);
 }
}'''

PROOF='''package moi3.performance;
import java.util.*;
import moi3.datamonitor.RangeFeed;
public class RangeProof {
 static void labels(Integer primary,Integer secondary,String first,String second){
  Map<String,String> feed=RangeFeed.read(60,100,primary,secondary);
  String[] labels=VehicleReadings.rangeLabels(feed);
  if(!labels[0].equals("tile.range."+first)||!labels[1].equals("tile.range."+second))throw new AssertionError(primary+"/"+secondary+" "+Arrays.toString(labels));
  VehicleReadings.Dial[] rows=VehicleReadings.levels(feed,VehicleReadings.RANGE);
  if(!rows[0].text.equals("60")||!rows[1].text.equals("100"))throw new AssertionError("values");
 }
 public static void main(String[] args){
  labels(7,8,"fuel","cng");
  labels(8,7,"cng","fuel");
  labels(9,7,"lpg","fuel");
  labels(7,3,"fuel","electric");
  labels(3,7,"electric","fuel");
  labels(6,0,"fuel","electric");
  labels(null,null,"fuel","electric");
  if(!VehicleReadings.demand(VehicleReadings.RANGE).containsAll(Arrays.asList("range.primaryEngine","range.secondaryEngine")))throw new AssertionError("demand");
 }
}'''

class BivalentRangeTest(unittest.TestCase):
    def test_labels_are_translated(self):
        for path in (PERFORMANCE/'resources/moi3/tile-runtime/i18n').glob('*.properties'):
            text=path.read_text(encoding='utf-8')
            for key in ('fuel','electric','cng','lpg'):
                self.assertEqual(text.count('\ntile.range.'+key+'='),1,path.name)

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'),'JDK required')
    def test_rows_follow_engine_types(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);feed=root/'RangeFeed.java';proof=root/'RangeProof.java'
            feed.write_text(FEED);proof.write_text(PROOF)
            path=os.pathsep.join((str(PERFORMANCE/'src'),str(MONITOR)))
            subprocess.run(['javac','--release','8','-encoding','UTF-8','-sourcepath',path,'-d',directory,str(feed),str(proof)],check=True)
            subprocess.run(['java','-Dmoi3.oncar=true','-cp',directory,'moi3.performance.RangeProof'],check=True)

if __name__=='__main__':
    unittest.main()
