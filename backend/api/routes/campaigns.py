"""Campaign planning and autopilot routes."""

from fastapi import APIRouter, HTTPException, Request, status

from backend.api.models.campaign import CampaignCreateRequest, CampaignUpdateRequest


router = APIRouter(prefix="/campaigns", tags=["campaigns"])


def _service(request: Request):
    return request.app.state.campaign_service


@router.get("")
async def list_campaigns(request: Request):
    return {"campaigns": _service(request).list_campaigns()}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_campaign(payload: CampaignCreateRequest, request: Request):
    try:
        return _service(request).create_campaign(payload.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/{campaign_id}")
async def get_campaign(campaign_id: str, request: Request):
    campaign = _service(request).get_campaign(campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return campaign


@router.patch("/{campaign_id}")
async def update_campaign(campaign_id: str, payload: CampaignUpdateRequest, request: Request):
    try:
        return _service(request).update_campaign(campaign_id, payload.model_dump(exclude_unset=True))
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Campaign not found") from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.delete("/{campaign_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_campaign(campaign_id: str, request: Request):
    try:
        if not _service(request).delete_campaign(campaign_id):
            raise HTTPException(status_code=404, detail="Campaign not found")
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/{campaign_id}/run")
async def run_campaign(campaign_id: str, request: Request):
    try:
        return await _service(request).start_campaign(campaign_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Campaign not found") from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/{campaign_id}/cancel")
async def cancel_campaign(campaign_id: str, request: Request):
    try:
        return await _service(request).cancel_campaign(campaign_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Campaign not found") from error

