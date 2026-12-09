"""Exercise actual HA config entries, checklist service and options in an isolated runtime."""
import asyncio
import json
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]

async def main():
    from homeassistant import bootstrap,loader
    from homeassistant.core import HomeAssistant
    with TemporaryDirectory(prefix='casud-ha-ci-') as td:
        shutil.copytree(ROOT/'custom_components',Path(td)/'custom_components',ignore=shutil.ignore_patterns('__pycache__'))
        sys.path.insert(0,td)
        hass=HomeAssistant(td)
        loader.async_setup(hass)
        try:
            config={'homeassistant':{'name':'CASUD smoke test','time_zone':'Indian/Reunion','latitude':-21.1,'longitude':55.5,'elevation':0,'unit_system':'metric','country':'RE','language':'fr'},'http':{'server_host':'127.0.0.1','server_port':18123},'persistent_notification':{}}
            assert await bootstrap.async_from_config_dict(config,hass) is hass
            await hass.async_start()
            from custom_components.casud import config_flow,coordinator
            from custom_components.casud.engine import model,source
            now=datetime.now(model.TZ);today=now.date();year=str(today.year)
            street='RUE EXAMPLE';sector='Tampon-D';key=source.row_key(street,'north','Tampon',sector)
            match={'key':key,'street':street,'detail':'north','commune':'Tampon','sector':sector,'links':{int(year):f'https://www.casud.re/sites/default/files/calendriers/A4-Calendrier-de-collecte-Tampon-{year}-Secteur-D.pdf'}}
            record={'pdf':next(iter(match['links'].values())),'sha256':'fixture','dates':{k:[today.isoformat()] for k in model.KINDS},'changed_at':now.isoformat(),'last_verified':now.isoformat()}
            data={'schema':1,'sector':sector,'years':{year:record},'last_success':now.isoformat(),'last_attempt':now.isoformat(),'status':'ok','error':None,'revision':'fixture'}
            def refresh(conf,path):
                assert conf['key']==key
                source.write_json(path,data)
                return data
            with patch.object(config_flow,'search_addresses',return_value=[match]),patch.object(coordinator.source,'update',side_effect=refresh):
                f=await hass.config_entries.flow.async_init('casud',context={'source':'user'});assert f['step_id']=='user',f
                f=await hass.config_entries.flow.async_configure(f['flow_id'],{'query':'EXAMPLE','commune':'Tampon'});assert f['step_id']=='address',f
                f=await hass.config_entries.flow.async_configure(f['flow_id'],{'address':key});assert f['type']=='create_entry',f
                await hass.async_block_till_done();entry=hass.config_entries.async_entries('casud')[0]
                assert entry.state.value=='loaded',entry.state
                c=entry.runtime_data
                todo=next(s.entity_id for s in hass.states.async_all() if s.entity_id.startswith('todo.casud'))
                assert hass.states.get(todo).state=='2',hass.states.get(todo)
                assert any(s.entity_id.startswith('calendar.casud') for s in hass.states.async_all())
                f=await hass.config_entries.options.async_init(entry.entry_id);assert f['step_id']=='init',f
                eid=model.uid(data,today,'OM');await hass.services.async_call('todo','update_item',{'entity_id':todo,'item':eid,'status':'completed'},blocking=True)
                assert c.completions[eid]['done'];assert hass.states.get(todo).state=='1';assert 'SUMMARY:✓' in model.ical(data,c.completions)
                await hass.services.async_call('todo','update_item',{'entity_id':todo,'item':eid,'status':'needs_action'},blocking=True)
                assert c.completions[eid]['done'] is False;assert hass.states.get(todo).state=='2'
                print('HA config flow, setup, options, shared checklist completion/undo, stable ICS: PASS',flush=True)
        finally:
            await hass.async_stop(force=True)

if __name__=='__main__':asyncio.run(main())
