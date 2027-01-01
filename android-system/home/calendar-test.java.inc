            View calendar=null;
            int slot=-1;
            for(int i=0;i<apps.getChildCount();i++){
                View row=apps.getChildAt(i);
                if(t.find(row,"Calendar")!=null){
                    calendar=row;
                    slot=apps.getFirstVisiblePosition()+i;
                    break;
                }
            }
            t.require(calendar!=null&&slot>=0,"Visible Calendar launcher");
            t.require(apps.getOnItemLongClickListener().onItemLongClick(apps,calendar,slot,apps.getItemIdAtPosition(slot)),"Hold app in drawer");
